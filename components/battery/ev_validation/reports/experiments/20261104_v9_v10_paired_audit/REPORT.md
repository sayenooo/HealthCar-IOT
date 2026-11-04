# Paired v9/v10 error audit — 4 November 2026

All 347 source/fold/vehicle/label keys match one-to-one. v10 here denotes the same Ridge/full/q90 variant for all profiles. This is posthoc development analysis, not a new model or independent test.

| Profile | Detected by both | Lost by v10 | Gained by v10 | Missed by both | Posthoc OR recall | Posthoc OR FPR |
|---|---:|---:|---:|---:|---:|---:|
| brand1 | 16 | 1 | 6 | 7 | 76.67% | 11.31% |
| brand2 | 7 | 1 | 1 | 7 | 56.25% | 12.12% |
| brand3 | 0 | 5 | 0 | 4 | 55.56% | 16.48% |

OR means flagging whenever either saved prediction flags. It is a diagnostic calculation, not a calibrated or accepted ensemble. It exceeds the false-positive limit in every profile and does not fix sensitivity in brand2/brand3.

Brand2: v10 loses EV209 and gains EV237. Both miss EV215, EV219, EV225, EV239, EV240, EV243 and EV247. Brand3: v10 loses all five v9 detections (EV404, EV424, EV465, EV473, EV492), gaining none; both miss EV405, EV419, EV462 and EV475. Exact records for every profile are in `paired_predictions.csv` and `summary.json`.

## Decision

Retain v9 and v10 as separate evidence. Neither global replacement nor a simple OR ensemble is supported. Do not choose profile-specific winners or lower thresholds using outer outcomes.

Next hypothesis: conditional response features may supplement the original features but are insufficient as their replacement. This is a hypothesis, not an established cause: v9/v10 also differ in supervision, model family and preprocessing.

## Bounded next experiment design — not executed or frozen yet

1. Compare original features, conditional residual features, and their concatenation under the same learning/evaluation setup. Use two fixed classifier families (regularized logistic and ExtraTrees), producing six candidates. Include original-only baselines so feature value can be measured without conflating classifier changes.
2. Preserve whole-EV outer roles. Refit the normal-response model, response scales and all feature transforms exclusively within each inner FIT partition. Do not reuse outer-trained residuals inside inner validation, or use saved outer scores as training features.
3. Select features/model using inner validation only. Keep separate normal-only calibration EVs and the original finite-sample threshold rule. Specify all hyperparameters and selection/tie rules in a hashed protocol before execution.
4. Report every profile, abstention/coverage and uncertainty. Original acceptance gates remain unchanged. Register all outcomes and stop this finite experiment even if it fails.
5. All 347 EVs remain exposed development data. A successful result requires a frozen final procedure and a compatible new physical-EV cohort. DTI is not yet eligible without channel/scaler/identity clarification.

Reproduce this audit: `python scripts/compare_v9_v10_errors.py` from the battery validation directory. No new training was performed in this audit.
