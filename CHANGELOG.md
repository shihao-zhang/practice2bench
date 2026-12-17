# Changelog

## v0.5.0rc1 · 2026-12-18

- Start from a familiar deliverable, a field, a direct assignment or an approved project. Use the installed authoring guide in a fresh conversation. The expert can correct a proposed workflow or stop without making a task.
- List one authorized Codex project by update window, or name exports from any of the four supported harnesses. Save a note, locate agreed terms locally, preview selected excerpts for a named recipient and withdraw entries. See [scope and privacy](docs/discovery.md).
- Keep the first reply and prior prompts separate from the final-answer audit. Review numbered answers before looking at their labels. Match prior outcomes to the same answer and expectation. Older receipts remain readable. See [handoff](docs/submission.md).
- Give live judges more precise output instructions after two grading faults on fresh submissions. The grading revision changes for live judgments. Existing recordings keep the earlier request format.
- Try the [release candidate](docs/release-v0.5.0rc1.md) and [report a friction point](docs/try-v0.5.md). The [two professional exercises](docs/practice.md) still run offline.

## v0.4.0rc1 · 2026-12-13

- Start with commercial diligence or a paper review. Each offline exercise includes a one-change variant, an anonymous choice before revealing the rubric, and a full replay of a correction. Use `p2b author demo --case repair` for the earlier walkthrough.
- Compare the private brief with the solver's instruction. Select a verbatim claim for each judged rule when needed. Record optional human feedback and inspect missing counterexamples. Existing frozen criteria retain their scoring behavior.
- Record expert time, peer review and institution-reported intake locally with `p2b pilot`. Retests use the existing per-task comparison. Family-level yields stay separate from task pass rates.
- See [candidate checks and limits](docs/release-v0.4.0rc1.md) and [the pilot guide](docs/pilot.en.md).

## v0.3.1 · 2026-12-13

- Require a current pre-reveal audit for both assignment and trace workflows. Keep the first decision visible in the task and avoid suggesting the answer.
- Include a separately sourced synthetic answer in the installed exercise. Check table structure separately from monetary correctness in the travel examples.
- Separate deterministic checks from incomplete grading, flag unequal discard rates, and retain reviewer decisions by task revision. Record verified denials alongside completed deliveries. Actual or unverifiable isolation failures still invalidate a run.
- Shorten both getting-started guides and update the architecture figure. See [what changed and what needs field validation](docs/release-v0.3.1.md) and [the review disposition](docs/reviews/v0.2.0-review.md).

## v0.3.0 · 2026-12-13

Expert authors can start with an assignment, selected materials or a recorded episode. Try `p2b author demo` offline, then use `p2b author guide` to work through an assignment. The CLI supports a separate interview, evidence-based calibration, explicit human review and separate solver and reviewer handoffs. [Release notes and checks](docs/release-v0.3.0.md)

The planned removal of `--agent`, `--config` and `p2b config snapshot/restore` was deferred for compatibility. Use the current command names for new projects.

### M3-3 · Review and handoff

- Run `p2b author demo` offline from the installed CLI. Compare a mistaken rejection with its repaired check in a private Chinese review sheet.
- Inspect frozen sources and answer locations, record a return and response, and bind explicit human approval to the reviewed evidence. Changed inputs require a fresh review.
- Export separate solver and reviewer directories with pinned manifests. A confirmed assignment can be tried before writing a rubric. Neither export submits a task to an external platform.

### M3-2 · Expert authoring

- Prepare a trace-free or multi-source assignment and confirm its exact scope before a separate interview. The installed CLI includes the authoring guide and a synthetic brief.
- Browse an Episode by event number. Stop at a human intervention to test a first decision, keeping the intervention out of the blind handoff.
- Validate multiple supporting excerpts per criterion. Check exact answer quotes and record their line ranges and hashes.

### M3-1 · Reliability

- Check the declared file set before grading. Workspace delivery and standalone verification reject missing or extra files.
- Preserve frozen inference settings, track model aliases and mark new comparisons without an independent baseline inconclusive.
- Quarantine contaminated interviews, distinguish empty audits, and mark unrecognized reads as unresolved.
- Skip excluded criteria, reject stale recorded judgments and require an actual violation for negative coverage.

## v0.2.0 — M2-6

The end-to-end workflow pairs a harness snapshot with a model, carries the subject's reported identity into independent grading and makes each decision inspectable. The README covers four harnesses, two task modes, paired runs, script trust, model vendors and data flow. `p2b demo --offline` can select a fresh output directory, and legacy command flags print migration hints. The original removal plan was revised in v0.3.0. See the [release evidence](docs/release-v0.2.0.md).

## v0.2.0a5 — M2-5

- Record the origin of each contrasting answer and warn when an eligible task lacks an independently written alternative.
- Calibrate positive, negative and adjacent examples against individual criteria. Reports retain actual evidence for both sides and identify criteria with only one observed side.
- Screen common failures across vendors. Exclude suspect tasks from ability counts until the expert records a resolution. Reassess new evidence.
- Check the expense examples' stated total against the itemized amounts. An independent Qwen3-4B answer exposed a correct printed total coupled with a missing 100-yuan allowance.

## v0.2.0a4 — M2-4

- Add `tools: sandboxed` to let native clients read files, compute and save artifacts through a workspace-scoped MCP server. Existing tasks default to document mode.
- Record tool policies and tool activity, terminate process trees on timeout and stop a batch on a boundary violation. Optional Python scripts run inside a local, offline Docker worker.
- Supply a synthetic tool-using expense task and a reproducible Linux trial using a local model with the Claude Code and OpenCode clients. [Tool execution and limits](docs/workspace.md)

## v0.2.0a3 — M2-3

- Add Claude Code, OpenCode and Antigravity adapters for native trace import, snapshots, document tasks and independent judging.
- Read OpenCode v2 exports through the official session command and capture actual model IDs from CLI-reported evidence.
- Support explicit numeric loopback model endpoints for Claude Code and OpenCode, with local endpoint disclosure and temporary profiles.
- Audit blind transcripts through the selected harness importer. Include three synthetic session formats, offline interoperability tests and opt-in real CLI smoke trials.

## v0.2.0a2 — M2-2

- Move Codex behind the adapter contracts and introduce portable combination references.
- Interleave selected combinations and preserve each requested and reported model, snapshot, phase and sequence.
- Require an independent model vendor for judged criteria. Compare multiple combinations pairwise with explicit evidence and an alert for multiple comparisons.

## v0.2.0a1 — M2-1

- Require enough observations, a two-sided Fisher exact p-value ≤ 0.05, and an A/B rate difference exceeding A/A spread for a directional comparison.
- Split authoring into preparation and a fresh blind interview. Export the frozen materials on request and audit the transcript for candidate-only fingerprints.
- Require per-call permission for external Python checks. The synthetic replay pins the five published files.
- Preserve a confirmed deterministic hard failure when the judge fails or cannot decide. Record the judge fault separately.

## 0.1.0 — 2026-12-04

First experimental release. Import local Codex rollouts, manually select a decision interval and attest the material snapshot, conduct blind authoring, freeze traceable criteria, run an isolated document task, and compare per-criterion results. The synthetic travel example includes an original failure, an alternative correct treatment of a missing invoice and an adjacent change of city.

The release supports Codex L0/L1 UTF-8 document tasks, a recorded judge for CI and an authenticated Codex judge for live scoring. Unpinned provider revisions, calibration of human-judged criteria and the small-sample regression heuristic limit interpretation. The author's real-event interview and longer-term field evaluation are separate from the synthetic test suite. Harbor oracle execution depends on an available container environment. [Acceptance evidence](docs/release-v0.1.0.md)
