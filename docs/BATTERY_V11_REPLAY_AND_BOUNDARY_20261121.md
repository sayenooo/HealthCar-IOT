# Battery v11: complete saved-model replay and numerical boundary handling

The original three development candidates now have one command that verifies their source/model bytes, loads the locally trusted models, and scores every known development vehicle without fitting. A real replay exposed a threshold-edge decision flip that calibration score tolerance alone did not detect.

## Observed defect and behavior

For brand3 EV 454, the saved calibration score and threshold both equal `0.24913440856444635`. Replay produced `0.24913440856444646`, a difference of approximately 1.11e-16. The original strict `score > threshold` comparison therefore changes from false to true even though the score satisfies the existing 1e-12 replay tolerance.

`research_threshold_decision` preserves that comparison as `strict_review_flag`. If `abs(score - threshold) <= 1e-12 + 1e-12 * abs(threshold)`, it returns `review_flag = null` and `decision_status = NUMERICAL_BOUNDARY_ABSTAIN`. Else it returns the original Boolean decision and `DECIDED`. This is a numerical guard, not a confidence interval, model retuning, or a claim of better recall. The guard uses the existing saved-model comparison tolerance; original model weights and thresholds are unchanged.

Consumers must check `decision_status` and handle nullable `review_flag`; they must not convert an abstention to a healthy state. CSV stores null as an empty field. `strict_review_flag` retains the raw unguarded Boolean for reproducibility. Historical frozen metrics remain based on the historical strict rule. Any future evaluation of the guarded interface must include abstentions in its coverage denominator and preregister their treatment.

## Actual execution, 21 November 2026

| Result | Observed |
|---|---:|
| Saved source-specific models executed | 3 |
| Previously exposed development vehicles scored | 347 |
| Fit-role vehicles | 244 |
| Normal-calibration vehicles rescored | 103 |
| Numerical boundary abstentions | 3 |
| Raw strict calibration decision flips | 1 |
| Model fits or threshold changes | 0 |
| Independent external vehicles scored | 0 |

All profile-specific verifiers run before the first joblib load. They are run again after scoring. Existing output folders and outputs overlapping model, source, receipt, or repository directories are rejected. A complete summary is not produced on inference failure. The CSV has one source-scoped vehicle per row, a role, score, frozen threshold, and both raw and guarded decisions; it contains no fault-label column or in-sample accuracy claims.

Validation: **66 passed in 15.87s, no skips**, comprising the saved-model replay tests, scorer tests, and existing post-fit smoke tests. Real integration tests forbid calls to ExtraTrees/LogisticRegression/Ridge/StandardScaler `fit`, replay all 347 vehicles, and verify that a modified actual model is rejected before any joblib load. Numerical regression tests cover the observed brand3 score, adjacent floats, ordinary decisions, and invalid values.

Environment: Linux, Python 3.12.14; numpy 2.3.5, pandas 2.2.3, scipy 1.17.0, scikit-learn 1.8.0, joblib 1.5.3, pytest 9.0.2. Native Windows and hosted CI were not executed by this run.

## Run

Use the existing three-model package from 19 November. Keep `MODELS`, `RAW`, and a new `REPLAY` output outside the checkout. `RAW` contains the checksum-pinned brand1/brand3 publisher archives. `TRIAD` is the saved triad manifest. The explicit flag is appropriate only for these trusted locally generated models; file hashes alone do not establish that arbitrary pickle files are safe.

```bash
python scripts/replay_battery_v11_three_models.py --brand1-out MODELS/brand1 --brand2-out MODELS/brand2 --brand3-out MODELS/brand3 --originals RAW --triad TRIAD --out REPLAY --allow-trusted-local-joblib
```

The successful process exit code means the development replay completed. The report explicitly remains `RESEARCH_REPLAY_COMPLETE_EXTERNAL_VALIDATION_BLOCKED`. It is not a deployment approval.

## Scientific completion is still blocked

The original frozen nested-development evidence is byte-checked by the runner and copied into a separately labelled historical section. These are **not** newly measured validation metrics:

| Profile | Historical recall | Historical FPR | Original numerical gates |
|---|---:|---:|---|
| brand1 | 70.00% | 7.74% | Met on development |
| brand2 | 56.25% | 6.06% | Recall below 70% |
| brand3 | 66.67% | 7.69% | Recall below 70% |

Thus two conditions remain: a new explicitly registered development experiment to address failed profiles without selecting on old outer outcomes, and a compatible physically independent fault-labelled evaluation cohort with normal controls. The all-vehicle replay cannot replace either condition. Frozen v11 models remain the baseline; any improved method gets a new version and a new preregistered protocol. Full Battery EV validation and G5/G6 stay open.

## External access check, 21 November 2026

- Liu et al., Applied Sciences 15(11):5795 describes eight BMS fields and manufacturer-confirmed faults. Its Data Availability Statement still says the data are not publicly shared and requests should go to **Shaofan Liu**. No data were acquired from this paper. Source: https://www.mdpi.com/2076-3417/15/11/5795 (Data Availability Statement; Data and Preprocessing).
- Zenodo record 19006180 lists sparse voltage snapshots and is restricted. It points to a newer version; that redirect returned HTTP 429 during this review, so the latest version's availability was **not verified**. Even access would not establish compatibility with the eight-channel v11 contract. Source: https://zenodo.org/records/19006180 .
- Previously audited Cao/EVBattery source limitations remain recorded in `BATTERY_INDEPENDENT_EV_VALIDATION_DATASET_TRIAGE_20261115.md`; they were not silently accepted as a new holdout by this replay.

An unsent data-access request and the actual predictions/logs are retained in `HealthCar_Battery_Replay_20261121.zip`. No external message or request was sent. No author-reported performance was copied into HealthCar results.
