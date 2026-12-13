# practice2bench

**[v0.3.0 stable](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.0) · Python 3.11+ · MIT**

Turn a professional decision into a task that others can attempt, review and revise. Start with a commission, a set of work documents or an explicitly selected agent session. An authoring agent prepares the files and asks about the deciding evidence. Experts define acceptable work. Institutions retain their own screening, review and acceptance process.

[中文](README.md) · [Authoring](docs/authoring.md) · [Release and verification](docs/release-v0.3.0.md) · [M3 requirements](docs/tasks/M3.md) · [v0.2.0 review](docs/review.md)

## Review a task offline

One repair ticket passed retesting exactly at the handoff. An earlier pass on a different ticket was followed by a reopening. Which tickets count? Decide first, then see how a check accidentally rejects a good answer with a different row order.

Install Git and [uv](https://docs.astral.sh/uv/). Dependency installation needs a connection. The replay itself runs offline without model accounts.

~~~sh
git clone --branch v0.3.0 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

Open `runs/first-task/review.html` in a browser. The private, Chinese-language review sheet contains interview notes and answers. Use only `solver/` for the trial. The separate `reviewer/` copy includes the rubric and samples. Both are drafts. Omit `--out` for a fresh directory on subsequent runs.

The materials and interview are synthetic. Judged criteria use recorded decisions. This exercises the workflow. Authoring time and independent evidence of differences between frontier models still require field tests.

## Bring an assignment

Give a terminal-capable authoring agent an authorized work brief and the following prompt.

> Read `p2b author guide` and help me author my first task. Summarize the role, recipient, work and decision in plain language. Ask one consequential question at a time. Wait for my confirmation before drafting. Avoid uploading, approving or searching unrelated projects.

Use `uv run --locked p2b` in a checkout. The guide is in Chinese and can be followed in the expert's language. It covers assignments with or without historical episodes, optional exploration of selected materials, and reference-first and trial-first workflows. [Review and handoff](docs/submission.md) · [Install and upgrade](docs/release-v0.3.0.md)

## Reuse the rubric for regression tests

![The expert and authoring agent develop a task. The p2b CLI validates it, runs the subject and judge, and records results locally.](docs/images/architecture.png)

*The figure shows the original v0.1.0 design. As of v0.2.0, the supported harnesses are Codex, Claude Code, OpenCode and Antigravity.*

The expert confirms that the original materials suffice and explains what an acceptable answer had to do. The authoring agent drafts criteria before seeing the candidate final answer. The CLI checks the cited passages and tests the rubric against errors and alternative correct answers. External harnesses run the subject and judge. The CLI contains no model SDK. Preview what each recipient will see with `--plan`.

The [design article (Chinese)](https://zyxooo.com/practice2bench/) explains the interview sequence. Its closing trial notes describe v0.1.0. The [v0.2.0 evidence](docs/release-v0.2.0.md) exercises the workflow on synthetic cases. Real work is still needed to measure authoring time, see whether the rubric captures expert judgment, and learn whether a report changes a decision to keep or roll back a configuration.

## Replay the expense regression task

Run the original offline exercise from the same checkout.

~~~sh
uv run --locked p2b demo --offline --out runs/replay
~~~

The replay imports 15 log records, selects an expense-review mistake and creates a six-criterion pack at `runs/replay/task`. Inspect `p2b/interview.md` for the reasoning and `p2b/samples/` for the contrasts. Choose a new `--out` directory on each replay. Omitting `--out` creates a fresh directory under `runs/`. For a standalone CLI, use `uv tool install "git+https://github.com/shihao-zhang/practice2bench.git@v0.3.0"`. Run the example commands from the checkout root.

| Sample | Expected outcome | Decision to inspect |
| --- | --- | --- |
| Original review | `valid_fail` | Claimed ¥2,180, exceeding the actual city's lodging cap, duplicating a meal allowance and including a missing receipt. |
| Correct review | `pass` | The line-by-line application of the policy gives ¥1,740. |
| Alternative correct review | `pass` | R08 is listed as pending and adds zero to this payment. |
| Adjacent task | `pass` on the variant | Moving R03 to Shanghai makes ¥600 payable and changes the total to ¥1,940. |

> **Python check scripts run with your account permissions.** The bundled replay verifies the shipped script fingerprints. Review all checks and imported helpers in an external pack. Use `--trust-checks` for a specific invocation once you trust its code. Use an isolated environment for unfamiliar code. [Script policy and grading](docs/verify.md)

## Build a task from your own work

Select the source with `--harness`. Choose the decision point, the evaluated output and the original materials. The indices below belong to the synthetic session. Execute `slice attest` once the expert confirms that the materials suffice. Session A prepares the task and previews what the interviewer will receive.

~~~sh
uv run --locked p2b import examples/travel-expense/trace/session.jsonl --harness codex --out runs/episode.json
uv run --locked p2b episode show runs/episode.json
uv run --locked p2b slice runs/episode.json --t0 8 --t1 9 --materials examples/travel-expense/materials --final examples/travel-expense/final --test-point full_delivery --out runs/slice
uv run --locked p2b slice attest runs/slice
uv run --locked p2b pack init runs/slice --id expense-01 --family expense --out bench/expense-01
uv run --locked p2b author context bench/expense-01 --interview --include-materials --recipient "my authoring Agent" --plan
~~~

A replaces `--plan` with `--json` in the last command. Give that output, including its interview prompt, to a fresh session B. B interviews the expert and drafts criteria with file tools disabled. A runs `p2b author audit-transcript TASK TRANSCRIPT` on the pre-reveal record, reveals the candidate answer, checks the evidence, prepares contrast samples and validates the pack. Tasks with incomplete materials belong in the archive. Store interview logs and private tasks locally. [Authoring Skill](skills/p2b-author/SKILL.md) · [Commands and rubric format](docs/authoring.md)

## Four harnesses and two task modes

A **combination** pairs a harness snapshot with a model. Snapshots inventory instructions, skills, permissions and other settings. Credentials remain references. Run `p2b harness list --json` for local versions and capabilities. Each adapter supports trace import, snapshot and restore, document delivery and judging. Live execution requires its CLI and an available model. The guides describe installation and the tested environments.

| Harness | Trace input | Document mode |
| --- | --- | --- |
| [Codex](docs/adapters/codex.md) | Local rollout JSONL | Native `codex exec` with restricted instructions and a model request |
| [Claude Code](docs/adapters/claude-code.md) | Selected project session JSONL | `claude --print` with a hosted account or explicit local service |
| [OpenCode](docs/adapters/opencode.md) | Official session export JSON (`opencode session export` in v2) | `opencode run` with a provider-qualified model ID |
| [Antigravity](docs/adapters/antigravity.md) | Selected native conversation log | Streaming `agy` with per-call tool policy checks |

`tools: none` is the default for new and existing tasks. It measures the model, supported runtime parameters and selected instruction text. An MCP-only change with identical effective inputs yields an inconclusive comparison. With `tools: sandboxed`, the harness uses controlled tools on a temporary copy of the materials and writes deliverables under the permitted paths. Preview tools, write scope, network policy, timeout and budget with `--plan`. A missing isolation capability gives a structured reason. OpenCode workspace trials require WSL or a Linux container. Workspace tools list files, read text, query CSV data with restricted SQL, and write draft and deliverable files. Optional Python execution requires a separately configured local Docker image. [Tools and environments](docs/workspace.md) · [Restore rehearsal](docs/run.md)

## Reproduce the three-vendor Linux trial

The GitHub Actions workflow installs the CLI on a temporary Linux host, authors a task with two independent model sessions, then alternates two combinations. Claude Code uses Alibaba Qwen, OpenCode uses IBM Granite, and a separate Claude Code judge uses Microsoft Phi. The runner downloads the quantized weights from the three official repositories and verifies the pinned revisions and SHA-256 hashes. Three endpoints listen only on loopback in an isolated network. The trial retains its synthetic interview, audit, deliverables, decisions and report.

In a repository where you have write access, including your own fork, open Actions → **Three-vendor release trial** → **Run workflow**. Download `synthetic-trial` to inspect `report.md`, `totals.json` and the raw criterion results. You can also inspect the saved release evidence. This route needs no model accounts. [Workflow and commands](.github/workflows/three-vendors.yml) · [Pinned weights](scripts/acceptance/three_models.json) · [Release evidence](docs/release-v0.2.0.md)

## Alternate combinations using hosted model accounts

This example requires signed-in Codex and Antigravity CLIs with available model quota. Continue from the offline replay. To use the task from a two-session interview, substitute its frozen directory for `runs/replay/task`. The subjects use models from OpenAI and Google. The judge uses an Anthropic model via Antigravity. Adjust the specific model IDs for your account. Snapshot discovery starts in the public example directory and may include repository instructions. Calibrate the sample decisions and preview the outgoing data.

~~~sh
uv run --locked p2b harness list
uv run --locked p2b pack calibrate runs/replay/task --judge fake
uv run --locked p2b snapshot --harness codex --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-A
uv run --locked p2b snapshot --harness antigravity --home examples/travel-expense --project examples/travel-expense --user-root examples/travel-expense --out bench/snapshot-B
uv run --locked p2b combo create --harness codex --snapshot bench/snapshot-A --model gpt-6.2-astra --out bench/a.yaml
uv run --locked p2b combo create --harness antigravity --snapshot bench/snapshot-B --model "Orchestrator (Carbon)" --out bench/b.yaml
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:Claude Sonnet 5.5 (Low)" --timeout 480 --budget 3600 --out runs/comparison --plan
~~~

After reviewing the recipients and inputs, execute the batch. Its order is A, B, A, B. If all four calls deliver an artifact, the two judged criteria require eight grading calls. Each record retains the combination, requested and reported models, artifacts, criterion decisions and data flow.

~~~sh
uv run --locked p2b run runs/replay/task --combo bench/a.yaml --combo bench/b.yaml --interleave --runs 2 --judge "antigravity:Claude Sonnet 5.5 (Low)" --timeout 480 --budget 3600 --out runs/comparison
uv run --locked p2b report runs/comparison --format md
~~~

Two observations per group exercise the schedule and fall below the directional threshold. For a regression decision, record your expectations first and repeat A to estimate variation. A directional result requires five eligible runs per comparison group, four A/A observations, two-sided Fisher p ≤ 0.05 and an absolute difference exceeding the observed A/A spread. Only passes and valid failures enter the ability denominator. Critical failures are listed separately. A confirmed deterministic hard failure and a concurrent judge fault both remain visible. Comparisons of three or more groups are pairwise. [Combinations and scheduling](docs/harness.md) · [Reading reports](docs/scoring.md)

Sample metadata records provenance. An eligible task without an independently sourced alternative answer receives a warning. Boundary coverage lists the samples that exercise rejection and acceptance for each criterion. If every eligible run from combinations representing at least two vendors fails the same criterion, the report flags `suspect_task` and excludes the task from the ability denominator pending expert review. Use `p2b task review TASK --resolve "findings"` to record the expert's conclusion. Judged criteria still require independent blind labels for validation.

## Data flow and compatibility

| Commands | Input and recipient |
| --- | --- |
| `import`, `episode`, `slice`, `pack init/validate`, `author reveal/audit-transcript`, `combo`, `task review`, `report` | Read and write selected local files. `snapshot`, `restore` and `harness list` may query a local CLI. |
| `author context` | Writes the context to stdout. Giving it to an interviewer exposes the listed material to that model service. The candidate enters the bundle after reveal. |
| `run` | The selected harness's service receives the instruction, frozen conversation, visible materials and selected instructions. Workspace tool results enter the subject's context. `--plan` covers both subject and judge destinations. |
| `verify`, `pack calibrate` | Trusted Python scripts execute locally. The selected judge receives one criterion, its necessary quote and the artifact. `--plan` lists filenames, byte counts and recipients. `--judge fake` replays local decisions. |
| `demo` | Replays a public synthetic task. `--offline` uses local recordings. Live mode saves its plan to `plan.json` in the output directory. |

The judge's model vendor must differ from all subject vendors. A conflict, unpinned model or unknown vendor withholds external decisions. Local checks proceed and judged criteria receive `undecidable` with a reason. For `verify`, supply the original artifact directory alongside its run metadata or declare the subjects with `--combo`. Keep real sessions, tasks, snapshots and run evidence in private directories.

The `--agent`, `--config`, `p2b config snapshot` and `p2b config restore` aliases were slated for removal in v0.3.0. This release retains them with migration hints for compatibility. Use `--harness`, `--combo`, `p2b snapshot` and `p2b restore` respectively. Prior task packs and run records remain readable. [Synthetic scenario](examples/travel-expense/README.md) · [Changelog](CHANGELOG.md)
