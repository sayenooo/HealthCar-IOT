# HealthCar Battery — original NC2023 frozen feature-table integrity (2026-11-15)

## Result

Read the four **actual** original GitHub source files in
`components/battery/ev_validation/data/processed/`:
`vehicle_feature_names.json`, and `brand1`, `brand2`,
`brand3_vehicle_features.csv`. Independently calculated SHA256
over each exact retrieved ASCII file's bytes and verified **4/4
match** against the original
`protocols/feature_augmentation_v11_freeze.json` published
frozen source hashes. The underlying experiment history and
original data files were NOT modified.

| Original development source | Cars | Normal | Fault-labeled | Predictors | Missing / nonfinite | Constant predictors |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| brand1 | 198 | 168 | 30 | 324 | 0 | **1** |
| brand2 | 49 | 33 | 16 | 324 | 0 | 0 |
| brand3 | 100 | 91 | 9 | 324 | 0 | 1 |

The two constant predictors in the original frozen data are:
- `median__volt__std` in **brand1**: 198/198 vehicles have the value exactly 1.0.
- `median__temperature_spread__delta` in **brand3**: 100/100 vehicles have the value exactly 0.0.

**Correction, 15 November 2026:** the original manually saved audit reported zero constants for brand1. Fresh reinspection of the original independently SHA-matched Oct-29 archive revealed that error. These predictors are retained; no model choice or original development result is changed.
The exact 324 frozen
feature names are present **in the original order** in every
source. Metadata columns are excluded from the predictor list;
the original brand3 CSV legitimately does not have the
`published_role` or `snippets_available` columns included in
brand1/brand2. There were **zero malformed rows, zero duplicate
within-source EV IDs, zero duplicated 324-feature vectors within
sources or between the three sources, and zero missing or nonfinite
predictor values**.

### Important scientific boundary

This is an **original frozen processed feature-table identity and
schema audit**, not proof of label accuracy, incident timing,
genuine distinct physical vehicle identities or full source
trace disjointness. Two physically overlapping cars could have
different aggregated 324-feature values. Every one of these
347 EVs has already been disclosed in model development,
so none is a fresh independent validation vehicle.

The original v11 primary-policy development recall for
brand1/2/3 remains **70.0% / 56.25% / 66.67%**, with brand2 and
brand3 missing the predeclared >=70% fault recall gate. A constant
feature is not a plausible explanation for the entire recall
deficit without a separately designed, properly validated
training-only ablation.

## New executable gate and test evidence

Added:
- `scripts/audit_battery_v11_frozen_feature_tables.py` —
  read-only, Python standard library only. Before processing it
  re-hashes the **original** 324-name file and three source CSVs
  against the original frozen v11 protocol SHA-256, validates
  exact source counts/classes, metadata/predictor separation,
  numeric finite values, uniqueness and cross-source identical
  feature vectors, and reports constant features. It never
  opens raw `.tar.gz` archives or unpickles models.
- `tests/test_audit_battery_v11_frozen_feature_tables.py` —
  nine synthetic adversarial cases for original hash tampering,
  missing predictors, nonfinite numbers, duplicate car IDs,
  duplicated vectors across profiles, constant features,
  forbidden label predictors and fail-closed CLI behavior.
- `reports/battery_v11_frozen_feature_quality_audit_20261115.json` —
  original source Git blob SHA-1 and SHA256 provenance and
  observed real 347-vehicle statistics.

The **exact local Python code and tests** matched the newly
committed GitHub blobs. Local Python 3.13.5 pytest execution:
**9/9 source audit synthetic tests PASS** and **17/17 PASS**
when combined with the eight independently tested NASA
processed-series audit tests.

This does **not** certify the 1.48 GB original NC2023 raw
archives, final three-model fit, saved `joblib` integrity replay
on real source data, full pinned Windows Python 3.12 test suite
or independent physical fault-labeled EV evaluation.
GitHub Actions runner allocation remains blocked (issue #18).

The Windows launcher now performs this source-table
gate before it attempts the NC2023 candidate fitting,
and includes the new tests in its `-TestOnly` suite.
Failing any frozen SHA, label or 324-feature contract blocks
the model training; no altered historical source is
ever repaired or overwritten silently.

**Scientific status: DEVELOPMENT-ONLY DATA QUALITY VERIFIED;
BATTERY EV VALIDATION / G5 / G6 STILL OPEN.**

### Independently confirmed correction, 15 November 2026

The owner's preserved `HealthCar_Battery_Development_2026-10-29.zip` (SHA-256 `f5563a6f4d306da7023dd14eff4de5f68f74ad5a5f439254ee2e367f68c0b434`) contains all three frozen processed NC2023 feature CSVs with byte-for-byte matching original v11 source SHA-256. Re-auditing all 347 EVs with pandas and NumPy confirmed the two constant predictors above and reproduced all three frozen normal-only calibration group hashes (59/12/32 EVs). This corrects the saved report/JSON metadata, **not** the original source files or experiments. The already committed standard-library `audit_battery_v11_frozen_feature_tables.py` computes constant predictors correctly; the previous manually exported report was incomplete. All external fault validation/G5/G6 gates remain open.
