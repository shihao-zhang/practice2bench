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
