# practice2bench

Turn a professional decision into a task someone else can attempt, review and revise. Try it first on your own agent to see whether it still meets your standards after a change in model, instructions or tools. You can also invite a colleague to try it independently.

**[v0.3.1](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [中文](README.md)**

[Design article](https://zyxooo.com/practice2bench/) · [First task guide in Chinese](docs/expert.md) · [Release evidence](docs/release-v0.3.1.md)

## Five-minute walkthrough

One repair ticket passed retesting at handoff. An earlier pass on another ticket was followed by a reopening. Which tickets count? Install Git and [uv](https://docs.astral.sh/uv/) and run these commands in a fresh directory. The initial install needs a connection. The exercise runs offline without a model account.

~~~sh
git clone --branch v0.3.1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

Open **`runs/first-task/review.html`**. Read the materials before expanding the four answers. One correct answer is rejected because of row order. Once the unnecessary rule is removed, it passes and the wrong answer still fails. The Chinese-language exercise uses synthetic materials and recorded judgments. It stops for human review.

## How it works

![An authoring agent interviews the expert and drafts criteria. The CLI checks evidence and exports separate copies before running and scoring agents.](docs/images/architecture.png)

- The expert confirms the assignment and available evidence. A separate interviewer drafts criteria before seeing the candidate answer. Audit the interview before reveal.
- Try a plausible mistake and an alternative valid answer. Test for both false acceptance and false rejection.
- Compare each model together with the harness that runs it. The judge must come from another model vendor. Insufficient evidence yields an inconclusive comparison.

## Author your first task

Start from a commission, a few selected documents or an agent session. A historical trace is optional. Give a terminal-capable authoring agent this prompt.

> Read `p2b author guide` and help me in English. Explain who asked for the work, who uses it, and which decision matters most. Ask one consequential question at a time. Wait for my confirmation before drafting. Do not send material elsewhere, approve the task or scan other projects without permission.

In a checkout replace `p2b` with `uv run --locked p2b`. [Authoring Skill](skills/p2b-author/SKILL.md) · [Trace and assignment workflows](docs/authoring.md)

## Use the finished task

1. **Test your own agent.** Run `p2b harness list` to check local capabilities. Estimate variation with repeated baseline runs (A/A), then alternate configurations (A/B). A shared failure across vendors warrants review of the task. [Setup and execution](docs/harness.md) · [Interpreting results](docs/scoring.md)
2. **Invite an independent attempt.** Run `p2b pack preflight TASK --json` with the frozen task directory. Give the solver copy first. Provide the reviewer copy separately once the attempt is complete. Institutions retain their acceptance standards. [Trial order and handoff](docs/submission.md)

## Supported harnesses

| Harness | Import | Document | Workspace | Judge |
| --- | :---: | :---: | :---: | :---: |
| [Codex](docs/adapters/codex.md) | ✓ | ✓ | ✓ | ✓ |
| [Claude Code](docs/adapters/claude-code.md) | ✓ | ✓ | ✓ | ✓ |
| [OpenCode](docs/adapters/opencode.md) | ✓ | ✓ | ✓ | ✓ |
| [Antigravity](docs/adapters/antigravity.md) | ✓ | ✓ | ✓ | ✓ |

These are adapter capabilities. Live execution requires the relevant CLI, model access and verified isolation. OpenCode workspace tasks require WSL or a Linux container. [Environment requirements](docs/workspace.md)

## Data flow and safety

| Operation | Inputs and recipients |
| --- | --- |
| Import, slicing, briefs, audits, preflight, reporting and export | The CLI works on selected local files. Your authoring service sees what you share in the conversation. Keep the private review sheet with the author. |
| `snapshot`, `restore`, `harness list` | May query installed CLIs. Snapshots may contain private instructions and configuration. |
| `author context` | Writes to stdout. Forwarding the result discloses the listed material to the interviewer. Use `--interview` for a blind interview. |
| `run` | The selected harness receives the prompt, frozen conversation, materials and selected instructions. Tool results enter the conversation. |
| `verify`, `pack calibrate` | Trusted scripts execute locally. Each judge request includes one criterion, relevant quotations and the answer. `--judge fake` replays local records. |
| `author demo`, `demo --offline` | Replay synthetic data locally. The live expense workflow calls the chosen services. |

Use `--plan` to preview context, execution, grading and export. Reports separate deterministic checks from full pass rates when a judge is unavailable. [Snapshots](docs/run.md) · [Verification](docs/verify.md)

> **Python checks run with your account permissions.** Review external checks in `p2b/checks/` and their imports. Use `--trust-checks` only for a trusted invocation. Isolate unfamiliar code.

## Evidence and limits

Inspect the [authoring exercise](examples/repair-handoff/README.md), [expense regression](examples/travel-expense/README.md) and [three-vendor trial](docs/release-v0.2.0.md). Authoring time, fidelity to expert judgment and the value of a rollback decision require real cases. [Release record](docs/release-v0.3.1.md)

## Compatibility

Older tasks and runs remain readable. Deprecated aliases still print migration hints. New reveals require an interview audit. [Changelog](CHANGELOG.md)
