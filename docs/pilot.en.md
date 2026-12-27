# Measuring expert effort and task intake

[中文](pilot.md) · [Entry schema](../schemas/pilot-entry.json) · [Single-task comparison](scoring.md)

Compare the institution's existing workflow (`usual`) with the same workflow plus the assistant (`assisted`). Before starting, agree on a common family catalog, admission rules, matched assignments, target model pair and budget. Cross over the experts between assignments where possible. Keep an entry for abandoned work and rejects. A peer should attempt the solver handoff before reading the rubric. Record the first response independently and review disagreements with the author.

~~~sh
p2b pilot record --id u01 --workflow usual --out bench/u01.json
p2b pilot record --id a01 --workflow assisted --task bench/task --solver bench/solver --answer bench/peer-answer --out bench/a01.json
p2b pilot report bench/u01.json bench/a01.json --json
p2b pilot report bench/u01.json bench/a01.json --baseline-runs runs/aa --runs runs/ab --json
p2b pilot schema --json
~~~

Use new private files. Both workflows can include a frozen task. Supply the solver and answer together to check the handoff and file inventory and record hashes. No answer text is copied. Mark practice data with `--synthetic`. Keep it separate from real entries. Only names of explicitly supplied files or directories are read as evidence. Opaque reference labels in records are never opened.

Ask the agent to record confirmed minutes for author and peer, including rework once per person, and the number and reasons for revisions. Unknowns stay null. Include an institutional admission reference, the family's catalog status, distinct anonymous person codes, a blind-first declaration and a peer receipt or response hash. Use `retest_ref` to reference manual review of the matched budget, fresh attempts, all failures and any judgments needing human review. These are declarations, not independent proof of identity or adoption.

The report counts each new family once within a workflow. Families shared across workflows are listed separately. Each hour-based yield divides the relevant family count times 6,000 by all person-minutes including rejected and abandoned work. Missing inputs can withhold a rate. Completed retests showing no clear difference are distinct from missing evidence.

Pass complete separate run roots for an earlier A/A baseline and an A/B retest, including every attempt. Only one pair per task is evaluated. The pilot checks versions and actual model identities, matching non-model conditions and the existing statistical criteria. For a family to count, at least one admitted task needs independent peer review and a supported direction. Partial judging, replay and discarded attempts cannot establish separation. Keep retries and original faults. The result describes the supplied records and does not pool model scores across tasks or establish a causal productivity gain.
