# G5 Charging Runtime — 1-ULP month_sin changes HGB branch (2026-11-14)

## Source evidence from the user's Windows command

The actual source-bound failed row diagnosis on original source ID 18757:

```json
{
  "status": "diagnosed",
  "frozen_source_verified": true,
  "target_row_id": 18757,
  "selected_model_family": "hist_gradient_boosting",
  "calibrator_present": true,
  "post_test_batch_size": 1737,
  "abs_reference_vs_runtime_batch": 0.0017090744542923586,
  "abs_reference_vs_stored_features": 0.0,
  "abs_reference_vs_reconstructed_features": 0.0017090744542923586,
  "abs_stored_vs_reconstructed_features_probability": 0.0017090744542923586,
  "abs_runtime_batch_vs_single_reconstructed_probability": 0.0,
  "runtime_notification_matches_reference": true,
  "numeric_feature_mismatch_count": 1,
  "numeric_feature_absolute_differences": {
    "month_sin": {"abs_delta": 1.1102230246251565e-16, "same_type": true}
  }
}
```

**This is a separate failure from the 3.33e-16 decimal serialization drift
that earlier changed the Charging source JSONL SHA.**

The actual frozen HGB+calibrated prediction from *saved original features*
is bit-for-bit equal to reference. The frozen HGB+calibrator on
*runtime-reconstructed features* differs by ~0.001709 (above existing strict
1e-9 replay tolerance). The two runtime prediction paths (batch and
single-row prediction on reconstructed features) match exactly. The
**only** numeric feature difference is a 1.11e-16 change in
`month_sin`. The observed model discontinuity is consistent with
a histogram-gradient-boosted decision boundary at a very narrow numeric
feature threshold. This evidence **does not** justify relaxing numeric
prediction tolerance or changing model/thresholds.

## Fix implemented (PR #30, stays Draft)

`components/charging/scripts/charging_runtime.py` exposes
`frozen_training_month_encoding(frame)`. This function:

- Consumes exactly three columns from *original frozen training features*
  (and a role mask): `start`, `month_sin`, `month_cos`, `role`.
- Uses `role=='train'` **only** and verifies timestamps are strictly
  earlier than frozen `train_end`. No test rows, target labels, prediction
  results, or alert decisions are accessed for canonical representation.
- Requires all 12 months present, their numerical sine/cosine encodings
  internally exactly identical per month, and each value within 1e-12
  of the independent mathematical formula.
- Produces a 12-key dictionary that retains the original IEEE float
  representation of month sine and cosine.
- In the Charging verification harness, only `month_sin` and `month_cos`
  are sourced from this frozen *train-only encoding*; the numeric model
  is unchanged and all dynamic historical features are recomputed from
  raw causal source records without peeking at future outcomes.

`scripts/verify_charging_saved_replay.py` reads the original SHA-pinned
`results/session_risk/session_features.parquet` **after**
`verify_package` verifies every pinned file digest and supplies this
training-only table consistently to batch and independent single-result
Charging runtimes. Existing 1e-9 output comparison, 1e-12 historical
numeric feature checks, notification logic, model weights and original
ZIP hash remain unchanged.

This change is intended to make the frozen training-time encoding
reproducible across mathematical library/platform boundaries rather than
suppressing a real model output difference. It is a candidate fix until the
frozen runtime completes all source events on Windows.

## Minimal Windows test: reuse the already-extracted original _001

The previous focused test already passed `charging_session_risk` and
retained the byte-exact original source reference under
`%USERPROFILE%\Documents\HealthCar_charging_focused_001\packages\HealthCar_Charging`.
So test the new runtime only, without rerunning source extraction, training,
Thermal, or the other components.

From **CMD**, with no local uncommitted modifications:

```bat
cd /d "%USERPROFILE%\Documents\HealthCar_G5_fix_20261114"
git fetch https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system.git test/g5-windows-combined-fixes && git switch --detach FETCH_HEAD
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" -m pytest -q tests\test_charging_frozen_training_month_encoding.py tests\test_charging_runtime.py tests\test_g5_charging_frozen_reference_roundoff_gate.py
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\verify_charging_saved_replay.py --package-root "%USERPROFILE%\Documents\HealthCar_charging_focused_001\packages\HealthCar_Charging" --output "%USERPROFILE%\Documents\HealthCar_charging_runtime_month_fix_001.json" --runtime-output "%USERPROFILE%\Documents\HealthCar_charging_runtime_month_fix_001.jsonl"
```

The new output paths must not already exist. The script ensures source
binding before loading model weights. On failure, inspect traceback and do
not claim a pass. On pass, it produces `all_passed=true`, detailed source-
specific replay counts and a runtime stream hash. **This is a focused
Charging result, not a full G5 12/12 or G6 matched two-run certificate**.
Next, run the previous safe Windows recovery command for fresh G5/G6
two-run outputs, never overwriting _007/_008.

The project still requires independent physical EV fault validation.
