# Charging focused runtime failure — source row 18757 (14 Nov 2026)

## Exact local evidence

Latest pinned Windows Python 3.12 focused run:

```
34 passed, 1 failed in 1.74s
charging_session_risk: passed
charging_runtime: failed
ValueError: 18757.prediction.value: changed numeric value
```

The 1 failed *unit test* was an **error-message wording** mismatch,
`test_extra_or_missing_rows_fail` expected `exceed` but the actual
`ValueError` said "More recomputed Charging events than expected".
Fail-closed count checks behaved as designed. The error wording is fixed
in `components/charging/scripts/session_risk_reference_gate.py` without
loosening any validation. This has **not yet been re-executed on the user's
Windows after the fix**.

The separate runtime failure occurs in
`scripts/verify_charging_saved_replay.py` on source row ID `18757`.
It happens in the recursive shared checker
`scripts/verify_battery_saved_replay.py::assert_result_matches`, when
comparing `actual['prediction']['value']` to the reference adapted
from the SHA-verified immutable Charging session-risk JSONL. The shared
numeric comparison already uses `np.isclose(..., atol=1e-9, rtol=0)`.
**Therefore it is NOT justified to call this the previous 3.33e-16
JSONL writer drift, nor to increase numeric tolerance**. It may be
>1e-9 numeric drift, a type/nonfinite problem, or feature-boundary behavior.

## Correct next action: read-only single-row model diagnosis

The repo now includes `scripts/diagnose_charging_runtime_row.py`. It
first verifies the source SHA binding (the same as the failed runtime),
then loads the **already-extracted, frozen original model** and raw
Charging data and computes only the failed row's charging-post test
batch. It compares the source-bound reference probability to:

- The existing Charging runtime post-batch prediction.
- Frozen model prediction from the *saved feature vector*.
- Frozen model prediction from the *runtime reconstructed feature vector*.
- Batch-vs-single prediction for the runtime feature vector.
- Differences between original saved and reconstructed numeric features.

The script uses the same `threadpool_limits(limits=2)` as the original
Charging verifier, never fits a model, never writes data or logs, and
prints only absolute differences, affected feature names, model family,
booleans and row counts. It does not print the private dataset rows,
asset identifiers, or model probabilities.

From the existing Windows working tree, run (in CMD):

```cmd
cd /d "%USERPROFILE%\Documents\HealthCar_G5_fix_20261114"
git fetch https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system.git test/g5-windows-combined-fixes
git switch --detach FETCH_HEAD
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" -m pytest -q tests\test_g5_charging_frozen_reference_roundoff_gate.py tests\test_g5_charging_runtime_row_diagnostic.py
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\diagnose_charging_runtime_row.py --package-root "%USERPROFILE%\Documents\HealthCar_charging_focused_001\packages\HealthCar_Charging" --row-id 18757
```

This does **not** repeat the expensive two-run G5 or rerun full Charging
or change existing failed output. Fix the responsible computation only
after the three model/feature discrepancy categories are observed. Then
run the exact Charging-only replay on a new folder and finally full
G5/G6 twice.

Status: scoped Charging and G5/G6 remain **OPEN**. PR Draft, unchanged
source ZIPs, model weights, SHA references and acceptance thresholds.
