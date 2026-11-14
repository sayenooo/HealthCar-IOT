# HealthCar G5 — Charging float-roundoff root cause and source-preserving fix (14 Nov 2026)

## Established from real Windows `_008` forensic

The user's pinned Windows Python 3.12 run passed **854 pytest tests** (21 skipped), five original ZIP source hashes, and nine of the twelve G5 verification steps. The tenth step, `charging_runtime`, failed at pinned reference SHA verification.

The **155,841-row** original vs emitted session-risk comparison established:

- 155,841 vs 155,841 rows; no additions, deletions, parse failures or reordered content detected.
- 24,153 rows with differences; each differs **only** in the numeric fields `estimate` and `fault_probability`.
- Maximum per-field absolute numerical drift: **3.3306690738754696e-16**.
- No change to `notification`, `review`, `recommendation`, identity, timestamps, model metadata, schema, or any other field.
- It is NOT a newline-only error; both historical `_007` and `_008` found `normalized_sha256_match=false`.
- Frozen original Charging session-risk SHA-256 remains:
  `bca2a17b5405ba7911c61b1a573565e03dbd7b8530b82f7fc6f62edbe00535a7`.

## Actual engineering defect

During `charging_session_risk`, the old verifier reconstructed the test predictions and **overwrote** `results/session_risk/healthcar_session_risk_results.jsonl` in the isolated extracted package. A floating-point drift on re-computation changed 24,153 decimal strings, even though the recorded decisions and other values were identical. The next `charging_runtime` step correctly refused that changed SHA-pinned file.

## Repair: preserve original, independently verify recomputed outputs

`components/charging/scripts/verify_session_risk.py` now **never writes** the SHA-pinned JSONL. It instead generates the same independent test predictions in memory as a stream, and `components/charging/scripts/session_risk_reference_gate.py` checks **every one** against the frozen saved original, with:

1. **Exact SHA-256 before and after** the streamed comparison, bound to the unchanged `reference/runtime_sources.json` manifest.
2. **Strict equality for all fields except two floating probabilities** — including source ID, timestamp, notification, review, recommendation, horizon and schema. No missing/additional or reordered events allowed.
3. Absolute tolerance **at most 1e-12**, relative tolerance effectively zero, only on `estimate` and `fault_probability`. This is ~3000 times tighter than the observed maximum drift; it does not allow semantic alert drift. Reject NaN/inf/out-of-range values.
4. Original reference is never rewritten, normalized, rounded to fake SHA agreement, or replaced.
5. New verification summary includes original SHA, record count, number of roundoff-only rows and maximum delta. The source-provenance code hash captures the helper and the source manifest.

The original Charging ZIP is **not** modified. Two additional repository paths are overlaid **only into the isolated work copy** using the G5 component registry: `scripts/session_risk_reference_gate.py` and `reference/runtime_sources.json`. The second path is required because the original frozen research ZIP does not include the later integration runtime-source manifest.

## Independent source-only verification completed

Using the original immutable source ZIP in a temporary research environment (not the user's Windows), the new stdlib gate was exercised on the full original 155,841 reference rows, both with exact events and with deliberate `~2.22e-16` synthetic differences in three rows. Both runs passed, and the original file's SHA remained intact. **13 local small negative/positive checks passed** covering numeric precision, missing/extra rows, original SHA, and forbidden changes. New repository regression tests cover these fail-closed paths; the *full repository test suite with the new changes has not yet run on Windows*.

## Focused Windows verification before repeating a heavy G5

On the existing draft branch, run just the relevant original-source Charging verification and frozen runtime. First fetch the updated draft branch as per earlier instructions, then from the worktree directory:

```cmd
cd /d "%USERPROFILE%\Documents\HealthCar_G5_fix_20261114"
git fetch https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system.git test/g5-windows-combined-fixes
git switch --detach FETCH_HEAD
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" -m pytest -q tests\test_g5_charging_frozen_reference_roundoff_gate.py tests\test_g5_charging_focused_runner.py tests\test_g5_windows_pinned_reference_text_io.py
"%LOCALAPPDATA%\HealthCar-g5-pinned-python312\Scripts\python.exe" scripts\run_g5_charging_focused.py --packages-dir "%USERPROFILE%\Documents\HealthCar_original_zips" --output-dir "%USERPROFILE%\Documents\HealthCar_charging_focused_001"
```

The focused runner verifies **all five original ZIP hashes before extraction**, extracts ONLY Charging into a **fresh** output path, overlays the patched frozen-reference gate and manifest, verifies that `verification_summary.json` contains the new strict reference attestation, then runs the original frozen `charging_runtime` step and confirms the SHA-pinned original has remained byte-identical. On failure, it records stage logs and retains `status=failed`. **It never claims full G5/G6 acceptance**, even when both Charging-only steps pass.

If the focused test passes: then rerun `scripts/recover_g5_g6_windows.ps1` without `-DiagnoseOnly` on the new branch. It selects a new output directory and carries out the root pytest + two complete original G5 runs + G6 strict comparison. Only actual 12/12 x2 plus `status=matched`, `runs_completed=2`, `do_not_consume=false` closes scoped engineering reproducibility.

**Current status:** Candidate fix implemented in DRAFT PR #30. The new original-source Charging model/runtimes have **not** yet been executed on the user's Windows after this fix. Do not merge, loosen scientific thresholds, or claim independent EV-failure validation.


**Additional full-size controlled stress check:** Independently re-read all 155,841 original immutable Charging reference records and applied a one-ULP `math.nextafter` change to both probability fields in exactly **24,153 records** (matching the observed number of changed rows, but with deliberately synthetic values). The new strict source-bound gate **passed**, reported `recomputed_roundoff_rows=24153` and max numeric difference **1.1102230246251565e-16**, and rechecked the unchanged original SHA-256 afterwards. This is a controlled gate test, **not an executed frozen ML prediction on Windows**.
