# Synthetic travel-expense review

Every person, policy, expense and conversation in this directory was created for the demonstration. The example contains one family of two tasks. The original task asks for a complete review of ten expense rows. The adjacent task changes only the city on R03 and records the expected consequence before running the verifier.

| Entry | Purpose |
| --- | --- |
| `trace/session.jsonl`, `materials/`, `final/` | Synthetic raw rollout, two contemporaneous files, and candidate document. |
| `task/` | Frozen original; six criteria, local checks, blind interview and sample artifacts. |
| `task-adjacent/` | Separate pack and frozen materials for the same task family. |
| `quickstart.py` | Uses the installed CLI to replay the recorded authoring decisions and optionally run a real Codex. |

The original authoring pass used the p2b-author Skill and a fresh agy Orchestrator (Carbon) session with the candidate withheld. Carbon simulated the finance reviewer from the provided policy, ledger and original failure. The published rubric condenses that draft into six independently assessable statements, retaining the prescribed distinction between hard constraints, organizational convention and personal preference. Each pack records the interview and reveal. The two judged criteria remain unvalidated.

~~~sh
p2b verify examples/travel-expense/task examples/travel-expense/task/p2b/samples/alt_correct --judge fake --trust-checks
p2b verify examples/travel-expense/task-adjacent examples/travel-expense/task-adjacent/p2b/samples/should_pass --judge fake --trust-checks
~~~

The fake decisions are keyed by submitted content. Copying a correct document to a directory named `should_fail` preserves its recorded decision. A new document without a recording requires a live judge or human review. The candidate and the pending-invoice alternative both total ¥1,740. The adjacent answer totals ¥1,940. [Run the example](../../README.en.md) · [Harbor preparation](../../docs/harbor.md)
