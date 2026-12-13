# Five synthetic travel contrasts

New variations on the published positive answer, constructed to exercise the v0.2.0 review concern. The earlier review bundle was unavailable. The primary expense task also uses the missing-total counterexample to calibrate the new format check.

| Directory | What changes | Expected deterministic result |
| --- | --- | --- |
| alias | Equivalent column labels and currency notation | All checks met |
| unreadable_column | Ambiguous numeric column | Only format fails. Monetary judgments are unavailable. |
| missing_total | No reported total | Only format fails. Row amounts remain checkable. |
| conflicting_row | Two inconsistent R03 prices | Only format fails. R03 cannot determine lodging. |
| business_error | Clear R03 amount above the city cap, total changed to match | Total and lodging fail. Format passes. |

[Regression tests](../../test_total_consistency.py)
