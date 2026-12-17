# Verify an artifact

> **A check is a Python program running with your account permissions.** For an external pack, inspect every script and helper before supplying `--trust-checks`. Use an isolated environment for unfamiliar code. The flag grants permission for a single invocation. `--plan` previews disclosures without executing code.

`pack init` issues a random `pack_origin` in the ledger and registers its authoring location under `~/.p2b/known_packs/`. `pack validate` at that location binds the current check files to the origin. The registry stores digests. A newly downloaded or legacy pack, or a copy with changed scripts, requires explicit trust. Set `P2B_HOME` to select a private state directory. The offline demo verifies the exact shipped check files against digests embedded in the installed tool before copying them into a new local pack.

Use a frozen task and a directory containing only the deliverable. Select an independent judge explicitly with `--judge HARNESS:MODEL`. The default runs local checks and marks judged criteria undecidable. The example ships recorded decisions for CI. See [combination provenance and vendor policy](harness.md).

```sh
p2b verify examples/travel-expense/task examples/travel-expense/task/p2b/samples/should_pass --plan --json
p2b verify examples/travel-expense/task examples/travel-expense/task/p2b/samples/should_fail --judge fake --json --trust-checks
```

## What reaches the judge

When `p2b/deliverables.json` exists, the complete file inventory must match it before the verifier runs checks or hands evidence to a judge. Older standalone tasks without this manifest accept one user-named file. A mismatch reports missing and unexpected paths. Workspace runs record it as an infrastructure error. Use `scratch/` for drafts.

An excluded post-reveal item gets `scored: false` and `basis_not_available_at_t0`. Its check and judge are skipped. A permitted omission on a positive clarifiable item supplies no evidence of rejection. Reports show the interview audit status separately from the verdict.

For each judged criterion, the judge receives its identifier, statement, basis, signed weight and clarification policy, every UTF-8 text file in the selected artifact directory, and the quoted source passage with its material-relative filename. A judged rule may include one explicitly selected, unique passage from the visible instruction through `claim_quote`. The plan shows this text. Each change to the selected claim affects the judge prompt and the recorded decision. Text newlines are normalized to LF. The prompt omits parent paths, combination identities, failed examples, candidate answers and defect anchors. Put only intended deliverables in the directory. Links, Windows reparse points and hidden artifact files are rejected for judged inputs.

`--plan` lists the receiving implementation and service, every criterion and its field names, artifact and material names, UTF-8 byte counts, SHA-256 hashes and the exact serialized prompt hash per request. The same inputs feed execution and the manifest in the verdict. Running a plan neither sends requests nor executes check scripts. A deterministic-only pack lists no judge requests.

## Check and judge results

A criterion can cite multiple sources. Keep the initial `source_anchor` and add `additional_anchors` with one file and exact quote per entry. Each quote is validated independently. Multiple excerpts from one file are separated by a line containing `[…]` in the judge prompt. Review `--plan` to see the complete inventory.

Checks and judges may return `evidence` as an array of file and quote pairs from the submitted answer. Each quote must appear exactly once in the named file. Use an empty array for an omission. A fabricated or ambiguous quote is a grading error. The verdict records validated line ranges and quote hashes in `artifact_evidence`. See the [result schema](../schemas/check-result.json) and [synthetic exercises](practice.md).

A trusted pack can implement `p2b/checks/name.py:check(artifact_dir, materials_dir)`. Return a `practice2bench.verify.CheckResult` or its dictionary with `status` and a nonempty `reason`. Each check gets a separate Python process with a 30-second timeout. Checks execute as local Python code under the current user's permissions. Review third-party checks before running them.

- `met`, `unmet`, and `undecidable` describe the statement as written. For a negative weight, write the statement as the prohibited behavior. A `met` result then records a critical failure. An unmet positive hard constraint is also a critical failure.
- A clarifiable requirement can be met by asking the relevant question. Missing a positive clarifiable requirement does not cause a failure. A post-reveal criterion whose basis at the decision point is unavailable or unknown is displayed with `scored: false`.
- A personal preference with `feedback_only: true` requires zero weight, method `judged`, no executable check and no selected claim. It stays visible for human feedback without a judge call or a vote on the result. A legacy zero weight alone still allows a violation.
- Every unvalidated scored judgment carries `needs_human_review: true`, including passes. The raw judge response is retained alongside the explanation. The four example contrasts help debug a rubric. Independent blind labels are needed before an expert marks a judged criterion validated.
- When an eligible task has a scored, deterministic hard-constraint violation, the outcome is `valid_fail` even if the judge times out, fails, or cannot decide. The verdict retains every judge problem in `judge_faults` and the individual criterion results. This outcome enters the ability denominator. A crash in a deterministic check retains infrastructure-error precedence.
- In the remaining cases, a missing executable, rate limit, judge timeout, empty response or malformed response gives `infra_error`. A timed-out SUT or exhausted run budget gives `timeout`. An archive-only task, unresolved scored criterion, or task without scored criteria gives `undecidable`. Successfully scored violations give `valid_fail`. Remaining eligible runs give `pass`.

`FakeJudge` looks up `p2b/fake-judge.json` using the SHA-256 of a sorted, compact JSON map of artifact-relative filenames to normalized text (UTF-8, literal Unicode). Within that record it looks up the criterion ID. An unknown artifact or criterion receives `undecidable`. Moving an identical artifact between sample directories preserves its decision.

## 核对新答卷 · Reviewing new submissions

在线评分请求要求只返回一个 JSON 对象，并优先逐字摘取一两处容易定位的短引文。含判分前言的响应或改写了全角标点的引文仍会记为评分故障，原始返回保留在本机。先查故障记录，得到许可再决定是否重评。重评同卷只增加判分记录。请将 v0.5 新在线请求与采用旧提示的评分分开比较。

Live judge requests use a revised response instruction and a separate scoring revision. Parse errors and inexact or ambiguous quotations remain faults. Inspect the retained response before authorizing another call. Recorded judgments keep their original prompt hashes. Regrading one submission still counts as one attempt.

## CodexJudge isolation

The adapter uses an empty temporary working directory and a separate temporary user profile for each decision. It sets `HOME`, `USERPROFILE`, `CODEX_HOME`, Unix XDG locations and Windows application-data locations. A small environment allowlist preserves the platform executable path, temporary directory, TLS/proxy settings, outer network restrictions and OpenAI authentication environment variables. For a file-backed Codex login it references only `auth.json` with a hard link inside the temporary profile. This needs a temporary directory on the same filesystem and permission to create the link. A Codex API key supplied via `CODEX_API_KEY` is also supported. Temporary authentication references and profiles are removed when the call ends.

When selected as judge for another vendor's model, the Codex adapter uses OpenAI with the pinned model. The service-side model version can change. Input bytes go over stdin. The native CLI is invoked with these options, followed by `-` for stdin.

```text
codex --no-daemon -a never exec --ephemeral --ignore-user-config --ignore-rules
  --skip-git-repo-check --sandbox read-only --color never --output-schema <schema>
  -c model_provider="openai" -c project_doc_max_bytes=0
  -c skills.include_instructions=false -c skills.bundled.enabled=false
  -c web_search="disabled" -c shell_environment_policy.inherit="none"
  --disable apps --disable hooks --disable plugins --disable shell_tool
  --disable unified_exec --disable computer_use --disable browser_use
  --disable view_image --disable skill_search --disable image_generation
  --disable multi_agent --disable multi_agent_v2 --disable memories
  --enable skip_host_skill_discovery -
```

The judge receives evidence through the prompt. Its working directory contains no artifact files, AGENTS.md, skill or MCP configuration. Built-in system instructions and organizational service policies still apply. A test plants synthetic instructions, skills, MCP settings and an unrelated environment secret and inspects the child execution boundary. Another test compares the complete prompts for identical artifacts placed under different sample and combination names.

The CLI adapter was smoke-tested with Codex CLI 0.171.0 using a synthetic answer of `4`. The live response marked it `met` and cited the value in `answer.txt`. Read the Codex [non-interactive guide](https://developers.openai.com/codex/noninteractive/) and [configuration reference](https://developers.openai.com/codex/config-reference/) for the CLI options.
