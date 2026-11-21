# Battery V12: pooled learning experiment — not promoted

The predeclared inner-selected pooled/local policy did not improve sensitivity.
Keep the existing V11 saved candidates. Battery EV validation, G5 and G6 remain open.

## Executed experiment

The protocol, experiment code and leakage tests were committed **before the real
experiment** in `6fe910d98a3f8396697b2bff3ed7b209fb4babf8`.
This is an exposed-development experiment on the same 347 NC2023 EVs, not a
fresh test. Five frozen outer folds and three inner folds per outer fold were used.
The experiment actually fitted 160 classifiers, with all preprocessing fitted
only on the appropriate FIT vehicles. Per-source normal-FIT normalization and
equal source/class weighting were compared using four fixed candidates:
local ExtraTrees, local logistic, pooled ExtraTrees and pooled logistic.
The primary policy selects a candidate independently per source using INNER scores.

| Profile | EVs | Faults detected | V12 selected recall | FPR | AUC | AP | Historical V11 recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| brand1 | 198 | 18/30 | 60.00% | 6.55% | 0.8398 | 0.5870 | 70.00% |
| brand2 | 49 | 8/16 | 50.00% | 6.06% | 0.7794 | 0.6899 | 56.25% |
| brand3 | 100 | 5/9 | 55.56% | 5.49% | 0.9182 | 0.3975 | 66.67% |

All three primary profiles fail the recall >=70% development gate. No outer
predictions were used to change the candidate family, winner selection or threshold.
There were no selected-policy numerical-boundary abstentions. Historical V11 is
context, not a fresh baseline execution: its candidate features and selection family
differ from this experiment. The within-V12 local and pooled variants are the controlled comparison.

## Error diagnosis and next hypothesis

All four V12 candidates miss brand2 EVs **215, 219, 225, 239, 240**. The diagnostic
union of their detections can find at most **11/16 (68.75%)** faults at these frozen
thresholds. That union is not a validated detector and has no FPR guarantee. This
only bounds this particular candidate family on this development run; it is not a
claim that every possible model or feature set is incapable of detecting them.

For brand3, pooled ExtraTrees and pooled logistic individually detect 7/9 faults
(77.78%) in the diagnostic outer table, but the predeclared INNER selection policy
does not reliably choose them. Selecting one now from outer outcomes would be
post-hoc selection; neither is promoted and neither closes validation.

Next research hypothesis: rare transient and persistence information may be lost
in existing median/IQR/q90 vehicle summaries. A future experiment should extract
finite, physically motivated snippet-level tail/exceedance-duration features for
voltage/temperature spreads, with source normal limits fitted strictly inside FIT.
First verify raw coverage and channel units; preserve all EV denominators; freeze
the feature list and nested protocol before computing new outer predictions.
The identified misses are now explicitly development-exposed. They must never be
represented as independent validation cases or used to tune a final-test threshold.

## Verification

- 18 tests passed, no skips (including actual-result audit and deliberate corruption).
- Separate audit checked 6,940 inner/outer candidate prediction rows, 60 role groups,
  selected-policy replay, calibration thresholds, guarded decisions, metrics and hashes.
- Tests reject evaluation/calibration contamination of training, outer vehicles in
  inner roles, changed decisions even after checksum updates, and false acceptance.
- Python 3.12.14, NumPy 2.3.5, pandas 2.2.3, scikit-learn 1.8.0.
- No saved V11 model, threshold or previous result was changed.

## Reproduce

Requires the three frozen processed feature tables and frozen source files listed
with SHA-256 in `docs/battery_v12_pooled_protocol_20261121.json`. The processed
tables were materialized from the original HealthCar development package; do not
substitute regenerated tables with different hashes. No model pickle is loaded.

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 scripts/experiment_battery_v12_pooled.py --out ../battery_v12_reproduction
python3 scripts/audit_battery_v12_pooled.py --out ../battery_v12_reproduction
HEALTHCAR_V12_RESULT=../battery_v12_reproduction python3 -m pytest -q tests/test_experiment_battery_v12_pooled.py tests/test_audit_battery_v12_pooled.py
```

Use a new output directory. The original run's complete predictions, roles,
calibration scores, selection tables, protocol, checksums and execution log are
retained in `HealthCar_Battery_V12_Experiment_20261121.zip`. Repository receipts
include the original summary, audit, tests and all-candidate diagnostics.
