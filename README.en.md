# practice2bench

**Turn professional judgment into a task a peer or an AI agent can attempt independently.** Start with an assignment, selected documents or a correction you made. An authoring agent helps draft the task, trace the evidence and test competing answers. The expert decides what matters and which alternatives are sound.

**[v0.4.0rc1 candidate](docs/release-v0.4.0rc1.md) · [v0.3.1 stable](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [中文](README.md)**

[Design notes](https://zyxooo.com/practice2bench/) · [First task](docs/authoring.md) · [Institutional pilot](docs/pilot.en.md)

## Five-minute walkthrough

**“Annual subscriptions from existing customers grew 12%, and a larger share of customers renewed.”** Would you sign off on that sentence for tomorrow’s investment committee?

Install Git and [uv](https://docs.astral.sh/uv/) and run the following in a fresh directory. Setup requires a connection. The exercises run offline in Chinese without a model account.

~~~sh
git clone --branch codex/v0.4-integration --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

Open **`runs/first-task/review.html`**. Read the ledger and the signed confirmation. Choose between two anonymous opinions before revealing how a narrow rule rejected valid reasoning and rewarded a lucky conclusion.

**Prefer research?** Run `uv run --locked p2b author demo --case research --out runs/paper` to review a hydrology paper. Does a 20% error reduction at new stations support a claim about unseen basins? [Both exercises and their controlled variants](docs/practice.md)

## How it works

![An authoring agent interviews the expert and drafts criteria. The CLI checks evidence and exports separate copies before running and scoring agents.](docs/images/architecture.png)

- Confirm the assignment and review exactly what the solver will receive. Agent traces are optional. A fresh interviewer asks about evidence without seeing the candidate solution.
- The agent proposes criteria. The CLI checks citations, versions and calibration. Code can recompute numbers. Judgments need reasons. You can leave preferences as feedback.
- A peer attempts the task before seeing the rubric. Revise missing instructions or overly narrow criteria and reassess. Institutions retain their own admission standards.

## Author your first task

Give an agent with terminal access the permitted scope and this request.

> Run `p2b author guide`. I want to start with work I once returned, corrected or paused. Summarize who needs the result and what decision it informs. Ask one question at a time. Wait until I confirm the assignment and inputs. Do not approve, send files or search other projects on my behalf.

Use `uv run --locked p2b` in a checkout. [Authoring Skill](skills/p2b-author/SKILL.md) · [Start with an assignment or a trace](docs/authoring.md)

## Use the finished task

1. **Independent review.** Use `p2b pack preflight TASK --json` to check evidence and missing counterexamples. Share only the solver copy for a blind attempt. Use `p2b pilot report` to separate expert effort, intake and retests. [Handoff](docs/submission.md) · [Pilot](docs/pilot.en.md)
2. **Agent regression.** Repeat one configuration to estimate variation (A/A), then interleave configurations (A/B). Multiple changes support a comparison of complete setups. Use a judge from a different vendor than every model under test. [Setup](docs/harness.md) · [Reports](docs/scoring.md)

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
| Import, slicing, briefs, audits, preflight, pilot records, reporting and export | The CLI works on selected local files. Your authoring service sees what you share in the conversation. Keep the private review sheet with the author. |
| `snapshot`, `restore`, `harness list` | May query installed CLIs. Snapshots may contain private instructions and configuration. |
| `author context` | Writes to stdout. Forwarding the result discloses the listed material to the interviewer. Use `--interview` for a blind interview. |
| `run` | The selected harness receives the prompt, frozen conversation, materials and selected instructions. Tool results enter the conversation. |
| `verify`, `pack calibrate` | Trusted scripts execute locally. Each judge request includes one criterion, the selected claim if any, relevant quotations and the answer. `--judge fake` replays local records. |
| `author demo`, `demo --offline` | Replay synthetic data locally. The live expense workflow calls the chosen services. |

Use `--plan` to preview context, execution, grading and export. Reports separate deterministic checks from full pass rates when a judge is unavailable. [Snapshots](docs/run.md) · [Verification](docs/verify.md)

> **Python checks run with your account permissions.** Review external checks in `p2b/checks/` and their imports. Use `--trust-checks` only for a trusted invocation. Isolate unfamiliar code.

## Evidence and limits

Synthetic exercises replay recorded judgments and stop before human approval. Both primary tasks also had independent model attempts. The [acceptance record](docs/release-v0.4.0rc1.md) includes a failed evidence citation on the first research review. Real trials are needed to measure expert time saved and additional accepted families that distinguish target models.

## Compatibility

Earlier tasks and runs remain readable. Use `p2b author demo --case repair` for the previous handoff and see the [expense regression](examples/travel-expense/README.md). Legacy zero weights retain their original behavior. [Changelog](CHANGELOG.md)
