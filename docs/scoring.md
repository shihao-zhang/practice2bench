# Regression reports

Each run directory contains `meta.json`, `artifacts/` and `verdict.json`. Supply one or more run directories or their parent directories. The report keeps raw per-run and per-criterion results and marks judged items that still need human review.

```sh
p2b report tests/fixtures/runs --aa cfgA --format json
p2b report tests/fixtures/runs --ab cfgA cfgB --format md
p2b report tests/fixtures/runs --ab cfgA cfgB --format html
```

## Interpret the counts

For each task and configuration, the ability denominator is `pass + valid_fail`. A row with 1 pass, 1 timeout and 2 infrastructure errors therefore reports 1/1 eligible and 4 total runs. Timeout, infrastructure error and undecidable counts remain visible. The report lists critical failures separately by run and criterion. It computes no compensating weighted score. A report compares matching task versions, frozen rubric revisions and criterion versions.

## A/A before A/B

Before changing a configuration, write down the tasks and criteria you expect to move. Run the original configuration several times and save those records separately. Then alternate the old and new configurations on the same tasks, holding the model, tools and budget fixed unless one of them is the intended change. Supply the configuration digests from `meta.json`.

```sh
p2b report ./ab-runs --aa CONFIG_A --ab CONFIG_A CONFIG_B --baseline-runs ./aa-runs --format md
```

For each task the v0 heuristic orders the eligible A/A runs by start time, splits them into two halves (the later half gets the extra observation when the count is odd) and takes the absolute difference of their pass rates. This observed spread is a descriptive heuristic. A/B differences inside the spread, including exact ties, yield “差异不足以判断” (`inconclusive`). Outside the spread, the sign gives “B 更好” or “B 更差”. Fewer than two eligible reference runs or an empty A/B denominator also give `inconclusive`. Even a zero spread is only what that small sample observed.

`--baseline-runs` may be repeated. Its records must be disjoint from the comparison records and precede them. Their run IDs and phase remain visible, and only the A/B observations enter the A/B rates. Without a separate directory, the report labels the reference as repeated runs from the supplied set. With `--ab`, the default reference configuration is A. When both snapshots produced identical effective settings, their comparison stays inconclusive even when observed rates differ. Earlier records without an effective configuration digest can still be compared by snapshot.

If only the verifier or rubric changed, run `p2b verify` on both configurations' retained artifact directories with the same frozen revision and compare the re-scored verdicts. Preserve the original run records. Start a new baseline when the task meaning changes.
