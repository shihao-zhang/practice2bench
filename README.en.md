# practice2bench

**Turn work you know into a task a peer or an AI agent can attempt independently.** Start with a project you remember, a pair of results tables or a memo you delivered. An authoring agent helps identify work worth delegating and draft the assignment and criteria. You decide which answers you could use and where evidence is missing.

**[Download v0.5.0rc1](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1) · [v0.3.1 stable](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.3.1) · Python 3.11+ · [MIT](LICENSE) · [中文](README.md)**

[Design notes](https://zyxooo.com/practice2bench/) · [First task](docs/expert.en.md) · [Trial and feedback](docs/try-v0.5.md) · [Institutional pilot](docs/pilot.en.md)

## Five-minute walkthrough

**“Annual subscriptions from existing customers grew 12%, and a larger share of customers renewed.”** Would you sign off on that sentence for tomorrow’s investment committee?

**Try it without installing.** Download `practice2bench-0.5.0rc1-demo.zip` from the [candidate release](https://github.com/shihao-zhang/practice2bench/releases/tag/v0.5.0rc1), extract it and open `index.html`. For the CLI, install Git and [uv](https://docs.astral.sh/uv/) and run these commands in a fresh directory. Setup requires a connection. The exercises run offline in Chinese without a model account.

~~~sh
git clone --branch v0.5.0rc1 --depth 1 https://github.com/shihao-zhang/practice2bench.git
cd practice2bench
uv run --locked p2b author demo --out runs/first-task
~~~

Open **`runs/first-task/review.html`**. Read the assignment and materials, then record your own decision and reasoning. Evaluate each of the two anonymous opinions before revealing which outcomes changed after a scoring revision.

**Prefer research?** Run `uv run --locked p2b author demo --case research --out runs/paper` to review a hydrology paper. The abstract claims a 20% reduction in error. What would you tell the editor? [Both exercises and their controlled variants](docs/practice.md)

## How it works

![An authoring agent interviews the expert and drafts criteria. The CLI checks evidence and exports separate copies before running and scoring agents.](docs/images/architecture.png)

- Reconstruct the work, the decision point and what a colleague would have seen. Correct or decline the suggestions. Limit any search to one approved project.
- A fresh interviewer records your first answer before discussing possible model errors. The agent proposes criteria. The CLI checks citations, revisions and prior prompts. Code can recompute numbers.
- Judge numbered submissions before seeing the grades. Recheck old and fresh answers after a revision. Peers attempt the task independently. Institutions decide difficulty and acceptance.

## Author your first task

Start a fresh conversation with an agent that can use your terminal. You can leave out files for now.

> Run `p2b author guide` and help me find my first evaluation task in my everyday work. Interview me in English.

Use `uv run --locked p2b author guide` in a checkout. Bring an assignment or just describe your work. Approve the scope before any search. [Authoring Skill](skills/p2b-author/SKILL.md) · [Project lists and notes](docs/discovery.md) · [Preparing a task](docs/authoring.md)

## Use the finished task

1. **Independent review.** Preview anonymous review with `p2b pack triage TASK --plan`. Check missing evidence with `p2b pack preflight TASK --json`. Share only the solver copy for an independent attempt. Use `p2b pilot report` to separate expert effort, intake and retests. [Handoff](docs/submission.md) · [Pilot](docs/pilot.en.md)
2. **Agent regression.** Repeat one configuration to estimate variation (A/A), then interleave configurations (A/B). Multiple changes support a comparison of complete setups. Use a judge from a different vendor than every model under test. [Setup](docs/harness.md) · [Reports](docs/scoring.md)

## Supported harnesses

| Harness | Import | Document | Workspace | Judge |
| --- | :---: | :---: | :---: | :---: |
| [Codex](docs/adapters/codex.md) | ✓ | ✓ | ✓ | ✓ |
| [Claude Code](docs/adapters/claude-code.md) | ✓ | ✓ | ✓ | ✓ |
| [OpenCode](docs/adapters/opencode.md) | ✓ | ✓ | ✓ | ✓ |
| [Antigravity](docs/adapters/antigravity.md) | ✓ | ✓ | ✓ | ✓ |

All four support explicit file imports. Project and time-window lookup currently requires a compatible Codex index. Live execution requires the relevant CLI, model access and verified isolation. OpenCode workspace tasks require WSL or a Linux container. [Environment requirements](docs/workspace.md)

## Data flow and safety

| Operation | Inputs and recipients |
| --- | --- |
| `work` | Lists and notes are private plaintext. Approve full local reads and excerpt disclosure separately. Withdrawal leaves exported copies intact. |
| Import, slicing, briefs, audits, preflight, pilot records, reporting and export | The CLI works on selected local files. Your authoring service sees what you share in the conversation. Keep the private review sheet with the author. |
| `snapshot`, `restore`, `harness list` | May query installed CLIs. Snapshots may contain private instructions and configuration. |
| `author context` | Writes to stdout. Forwarding the result discloses the listed material to the interviewer. Use `--interview` for a blind interview. |
| `run` | The selected harness receives the prompt, frozen conversation, materials and selected instructions. Tool results enter the conversation. |
| `verify`, `pack calibrate` | Trusted scripts execute locally. Each judge request includes one criterion, the selected claim if any, relevant quotations and the answer. `--judge fake` replays local records. |
| `author demo`, `demo --offline` | Replay synthetic data locally. The live expense workflow calls the chosen services. |

Use `--plan` to preview context, execution, grading and export. Reports separate deterministic checks from full pass rates when a judge is unavailable. [Snapshots](docs/run.md) · [Verification](docs/verify.md)

> **Python checks run with your account permissions.** Review external checks in `p2b/checks/` and their imports. Use `--trust-checks` only for a trusted invocation. Isolate unfamiliar code.

## Evidence and limits

The offline exercises use synthetic cases and recorded judgments. Both variants also had independent model attempts. See the [acceptance record](docs/release-v0.5.0rc1.md) for the initial grading faults, reassessments and open review questions. Expert time saved and additional accepted task families that distinguish target models still need a field trial.

## Compatibility

Earlier tasks and runs remain readable. Use `p2b author demo --case repair` for the previous handoff and see the [expense regression](examples/travel-expense/README.md). Legacy zero weights retain their original behavior. [Changelog](CHANGELOG.md)
