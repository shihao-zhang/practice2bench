# Configuration regression report

Heuristic v0: split the chronological eligible A/A runs into two halves. Compare their absolute pass-rate difference with the absolute A/B difference. A tie or missing baseline yields inconclusive.

## improves

- cfgA — passed 0/2 eligible, 2 runs, 2 valid failures, 0 timeout, 0 infrastructure error, 0 undecidable
- cfgB — passed 1/1 eligible, 1 runs, 0 valid failures, 0 timeout, 0 infrastructure error, 0 undecidable

### A/A observations

cfgA — early 0/1, late 0/1, observed spread 0/1

Baseline source — repeated runs in the supplied set.

### A/B comparison

cfgA → cfgB — 0/2 → 1/1. B 更好 (B better).

### Critical failures

- improves-cfgA-1 — limit
- improves-cfgA-2 — limit

### Run details

#### improves-cfgA-1 · cfgA · task v1 · valid\_fail

- limit v1 — unmet. Limit exceeded.

#### improves-cfgB-1 · cfgB · task v1 · pass

- limit v1 — met. Within limit.

#### improves-cfgA-2 · cfgA · task v1 · valid\_fail

- limit v1 — unmet. Limit exceeded.

## regresses

- cfgA — passed 2/2 eligible, 2 runs, 0 valid failures, 0 timeout, 0 infrastructure error, 0 undecidable
- cfgB — passed 0/1 eligible, 1 runs, 1 valid failures, 0 timeout, 0 infrastructure error, 0 undecidable

### A/A observations

cfgA — early 1/1, late 1/1, observed spread 0/1

Baseline source — repeated runs in the supplied set.

### A/B comparison

cfgA → cfgB — 2/2 → 0/1. B 更差 (B worse).

### Critical failures

- regresses-cfgB-1 — limit

### Run details

#### regresses-cfgA-1 · cfgA · task v1 · pass

- limit v1 — met. Within limit.

#### regresses-cfgB-1 · cfgB · task v1 · valid\_fail

- limit v1 — unmet. Limit exceeded.

#### regresses-cfgA-2 · cfgA · task v1 · pass

- limit v1 — met. Within limit.

## within-noise

- cfgA — passed 1/2 eligible, 2 runs, 1 valid failures, 0 timeout, 0 infrastructure error, 0 undecidable
- cfgB — passed 1/1 eligible, 4 runs, 0 valid failures, 1 timeout, 1 infrastructure error, 1 undecidable

### A/A observations

cfgA — early 0/1, late 1/1, observed spread 1/1

Baseline source — repeated runs in the supplied set.

### A/B comparison

cfgA → cfgB — 1/2 → 1/1. 差异不足以判断 (inconclusive).

### Critical failures

- within-noise-cfgA-1 — limit

### Run details

#### within-noise-cfgA-1 · cfgA · task v1 · valid\_fail

- limit v1 — unmet. Limit exceeded.

#### within-noise-cfgB-1 · cfgB · task v1 · pass

- limit v1 — met. Within limit.

#### within-noise-cfgA-2 · cfgA · task v1 · pass

- limit v1 — met. Within limit.

#### within-noise-timeout · cfgB · task v1 · timeout

Synthetic timeout

#### within-noise-infra\_error · cfgB · task v1 · infra\_error

Synthetic infra\_error

#### within-noise-undecidable · cfgB · task v1 · undecidable

Synthetic undecidable
