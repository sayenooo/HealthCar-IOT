# G5 Thermal — immutable original ZIP integrity preflight (13 November 2026)

**Result: read-only local original-package preflight PASS**, without a Parquet parser, PyArrow, joblib deserialization, predictions or new EV scientific claims.

## What actually ran

An independently implemented `preflight_thermal_original_archive.py` was executed in the controlled local research container against the user's actual `HealthCar_Thermal_Research_Package(2).zip`, not a synthetic fixture. It compared the SHA-256 of the **entire original ZIP** with the frozen research registry, then streamed and SHA-256 verified **29 ZIP members** against the original embedded `EVIDENCE_SHA256.json`, including the pinned grid, all four original raw CUPRA Parquets, all 16 original frozen model entries, source manifests, quality logs and archived result streams. ZIP member duplicates and malformed Parquet file framing were checked. The script never loaded pickle-backed models.

| Bound original-package property | Verified value |
| --- | ---: |
| Whole archive SHA-256 | `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4` |
| Completed 10s grid member SHA-256 | `a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe` |
| Original embedded evidence members rehashed | **29/29** |
| Original CUPRA raw Parquet members rehashed | **4/4** |
| Frozen horizon model members rehashed | **16/16** |
| Original road EV source identifiers | **CUP2, CUP3, CUP4, CUP5** |
| 10-second snapshot rows from immutable original source audit | **90,579** |
| Original source recording segments | **1,683** |
| Archived original thermal model events (lines) | **169,208** |
| Archived original feature-quality events (lines) | **36,185** |
| Archived common result events, including quality | **205,393** |
| Original execution_summary.json self-audit checks | **82 / 82 marked passed** |

The three original archived event stream counts are **not interchangeable**: `169,208` original model event lines + `36,185` quality event lines = `205,393` total original common result lines. None equals the **362,316** normalized results that the newer source-aware runtime is expected to emit from 90,579 snapshots (four normalized branches per snapshot). This distinction was independently checked and corrected during local preflight.

Local original-data preflight result: `status=passed`, `verified_member_count=29`, `original_parquet_decoded=false`, `frozen_models_deserialized_or_inferred=false`, `original_thermal_new_input_passed=false`, `five_component_g5_passed=false`.

## Committed reproducer and tests

- `scripts/preflight_thermal_original_archive.py` is a pure-standard-library read-only integrity verifier. It requires the exact frozen original archive, valid source/model/reference file hashes and counts, and emits a new `summary.json` or fail-closed `do_not_consume=true` report.
- `tests/test_preflight_thermal_original_archive.py` contains synthetic safe ZIP/Parquet-magic checks and negative tamper tests, including whole-archive mismatch, fake Parquet footer, wrong archived research check status, missing expected result line and duplicate ZIP member. **These tests have been added, but GitHub CI has not completed them successfully at this checkpoint.**
- The identical research test scope was proven locally on the *real* ZIP by the preflight execution; this does **not** imply the exact newly committed code SHA has had a successful CI execution.

Example:

```bash
python scripts/preflight_thermal_original_archive.py \
  --original-thermal-zip /private/HealthCar_Thermal_Research_Package2.zip \
  --output /private/new_thermal_preflight.json
```

## CI / original inference blockers

GitHub Actions runs on the latest PR revisions began **failing before a runner was assigned**: the Jobs API returned `runner_id=0`, an empty `steps=[]`, and elapsed execution of just a few seconds. Even the old independent Battery checkpoint job failed, which does **not** establish a Thermal unit-test assertion failure. For specific run #43381071771, no usable job logs were available and all three jobs were blocked. Current public GitHub Status showed Actions operational; the repository's own runner/billing/quota diagnostic **has not been retrieved**. The workflow no longer downloads an optional 54-MB PyArrow wheel on each commit; it keeps only short-lived source-only code artifacts.

The original offline environment lacks `pyarrow`/`fastparquet` and cannot contact PyPI from the local container. **Therefore the new `run_thermal_new_input.py` was NOT executed against the original Parquet** and the entire five-original-ZIP G5 12/12, independent G6 double replay and scientific EV fault/control validation remain unaccepted. Original source hash validation is not a replacement for model inference.

**User action to unblock CI:** Open the [failed GitHub Actions run #43381071771](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/actions/runs/43381071771) and send just the job banner/error text or screenshot showing the reason for a job with no runner (e.g. account-level Actions execution limit or billing notification). Do **not** send tokens, secrets, payment details or security codes. If private project access is limited, the latest source remains in Draft PR #14.

## P0 next acceptance

1. Restore runner allocation and see **actual Python 3.11 and 3.12 test output** for Thermal new-input, preflight tests, and the old Battery regression checkpoint.
2. Run true original private source CLI `prepare_thermal_verified_input.py` then `run_thermal_new_input.py` for a bounded `CUP2_00343` segment with PyArrow available (no future-target leakage); verify each emitted event and quality state against original historical references, with correct distinction between archived eligible targets and additional causal forecasts.
3. Reproduce full 90,579 snapshots → 362,316 normalized records within bounded memory/time and compare per-record hashes/semantics. Do not mark 355,779 partial output lines as PASS.
4. Rerun all five sources' 12 real G5 stages, then a **second independent complete run** in a fixed Python 3.12 environment with full wall/RSS evidence. Only after those passes can G5/G6 engineering acceptance change. Independent field-fault science still separately depends on approved external test data.

**No main merge, no claim that source-only archiving validates EV physical failures.**
