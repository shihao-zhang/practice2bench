# Regression reports

Each run directory contains `meta.json`, `artifacts/` and `verdict.json`. Supply one or more run directories or their parent directories. The report keeps raw per-run and per-criterion results and marks judged items that still need human review.

```sh
p2b report tests/fixtures/runs --aa cfgA --format json
p2b report tests/fixtures/runs --ab cfgA cfgB --format md
p2b report tests/fixtures/runs --ab cfgA cfgB --format html
```

## 比较前先确认

每组两次用于观察调度，低于方向判断所需次数。正式比较前先登记预期，重复运行 A 估计波动。每组至少 5 次有效作答、独立 A/A 至少 4 次、双侧 Fisher 检验 p ≤ 0.05，且差异超过观察到的波动，报告才给出方向。能力分母只计通过和有效失败。关键失败单列，确定性硬约束失败与 judge 故障同时发生时，两项证据都保留。三组及以上逐对比较。[组合与交替调度](harness.md) · [报告解释](scoring.md)

对照样本记录来源。可计分题缺少独立的“不同但正确”样本时会提示复核。边界覆盖按判据列出能识别错误和能接受合理答案的样本。当比较覆盖至少两家已知模型厂商、每个组合都有有效作答，且所有有效作答都违反同一条判据时，报告标为 `suspect_task`，暂从能力分母中移出，供专家检查材料与判据。复核结论可按真实难点或题目缺陷分别记录。未经独立盲标的判据仍需人工复核。

## Interpret the counts

For each task and combination, the ability denominator is `pass + valid_fail`. A row with 1 pass, 1 timeout and 2 infrastructure errors therefore reports 1/1 eligible and 4 total runs. Timeout, infrastructure error and undecidable counts remain visible. The report lists critical failures separately by run and criterion. It computes no compensating weighted score. A report compares matching task versions, frozen rubric revisions and criterion versions.


The JSON `score_views` object separates the full pass rate from the deterministic checks for each combination. The raw five outcome counts remain available. A confirmed deterministic hard failure stays `valid_fail` even if the judge failed. When a scored judgment is missing, the full pass rate is unavailable. The affected A/A spread and A/B direction are withheld. A deterministic pass requires all applicable local requirements to be satisfied. Failed checks, unusable deliveries and timeouts cannot supply a pass. A judge-only error still permits inspection of completed deterministic checks. Older rows with no method cannot establish deterministic coverage.

The report compares the fractions of observed attempts lost to timeout, infrastructure error or indeterminate results. Unequal rates produce an `attrition_difference` warning with both denominators and the signed difference B minus A. Baseline observations are separate. A warning flags possible selection bias and makes no claim of significance.

## Inspect shared failures before interpreting a score

The report lists which positive and negative samples have actually exercised each criterion. A single-sided criterion needs a contrasting example. Records without a calibration cannot establish coverage. When several runs have distinct frozen evidence, the report presents their views individually. Reporting reads saved observations and makes no model calls. [Prepare sample evidence](authoring.md#exercise-both-sides-of-a-criterion)

The all-failure screen is a heuristic. It requires two or more combinations, at least two known model vendors, and at least one eligible observation in every combination. If every eligible run fails and their scored violations share a criterion, the task is flagged `suspect_task`. The report identifies the shared criteria, vendors and number of observations. Its raw runs and critical failures are preserved. For ability comparisons, these observations are excluded until an expert reviews the task. Genuine difficulty can also explain a common failure.

Check the snapshot, the range of accepted answers, and whether a requirement should allow a clarifying question. Record the conclusion against the task revision.

```sh
p2b task review TASK --decision genuine_difficulty --criterion lodging --resolve "The original material includes the cap. Both acceptable layouts pass."
```

The task ledger saves the note, time and revision digest. A local index under `~/.p2b/task_reviews/` lets reports over previous runs on this machine find the resolution. Keep the note in the private task when it includes professional context. Use `--decision genuine_difficulty` for a confirmed difficulty on this revision. Repeat `--criterion ID` to scope it to specific shared failures. Omitting the IDs applies the decision to the entire revision. With `--decision task_defect`, observations on that revision are excluded from ability comparisons even if a later run passes. The raw counts remain visible. A new revision requires new evidence. The legacy `--resolve NOTE` form without a decision covers only earlier observations.

For a shared failure, inspect accepted independent alternatives and examples the rubric unexpectedly rejected. The reminder can help decide what to review first. Calibration by itself does not clear a suspect task. This review has a different purpose from `pack review`, which controls the handoff.

## A/A before A/B

Before changing a combination, write down the tasks and criteria you expect to move. Run the original combination several times and save those records separately. Then alternate the old and new combinations on the same tasks, holding the model, tools and budget fixed unless one of them is the intended change. Supply the combination digests from `meta.json`.

```sh
p2b report ./ab-runs --aa COMBO_A --ab COMBO_A COMBO_B --baseline-runs ./aa-runs --format md
```

The report gives a direction only when all three conditions hold.

1. Each A/B group contains at least five eligible outcomes. Its A/A reference contains at least four. Only `pass` and `valid_fail` count.
2. The two-sided Fisher exact p-value is at most 0.05. Its null hypothesis is equal pass rates with independent observations and fixed margins. The calculation sums the probabilities of tables at least as unlikely as the observed table.
3. The absolute A/B rate difference exceeds the observed A/A spread. This spread is a descriptive heuristic. Order eligible baseline runs by start time, split them in half, and take the absolute rate difference between the halves. For an odd count the second half gets the extra observation.

Otherwise the report returns `inconclusive` and explains why. It prioritizes identical effective settings, then insufficient samples, a nonsignificant test, and a difference within the baseline spread. It shows the Fisher p-value whenever both groups have observations. For example, 4/4 against 3/4 has p = 1 and insufficient observations. A stable baseline with 5/5 against 0/5 has p ≈ 0.008 and supports a direction. The thresholds live in [statistics.py](../src/practice2bench/report/statistics.py). Correlated runs or repeated comparisons limit the interpretation of a p-value.

`--baseline-runs` may be repeated. Its records must be disjoint from the comparison records and precede them. Their run IDs and phase remain visible, and only the A/B observations enter the A/B rates. Without a separate directory, the report labels the reference as repeated runs from the supplied set. With `--ab`, the default reference combination is A. When both snapshots produced identical effective settings, their comparison stays inconclusive even when observed rates differ. Earlier records without an effective combination digest can still be compared by snapshot.

For runs recorded with `phase: ab`, a directional claim requires a separate A/A baseline. Its last end time must precede the first comparison start. Baseline observations appear in the A/A section and the raw log. The per-combination totals cover the comparison set alone. Legacy records without a phase retain their historical exploratory interpretation. A missing or mixed model identity in combination records prevents a directional claim. Two requested names for the same reported model under equivalent effective conditions cannot establish a change.

If only the verifier or rubric changed, run `p2b verify` on both combinations' retained artifact directories with the same frozen revision and compare the re-scored verdicts. Preserve the original run records. Start a new baseline when the task meaning changes.
