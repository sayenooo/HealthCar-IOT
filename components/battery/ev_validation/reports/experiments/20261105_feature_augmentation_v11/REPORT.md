# Feature augmentation v11 — completed 5 November 2026

**Battery EV Validation remains ACTIVE. The preregistered primary policy does not pass every profile.**

Six finite candidates compared original, response and combined representations under the same two classifier families. All 347 disclosed EVs were scored; 719 checks passed. Protocol/code commit before evaluation: `1b5964b55a37cf5cbc2f387bd31227b4b708d597`.

## Primary result: inner selection among all six candidates

| Profile | TP / anomalies | FP / normal | Recall | FPR | AUC | AP | Gates |
|---|---:|---:|---:|---:|---:|---:|---|
| brand1 | 21/30 | 13/168 | 70.00% | 7.74% | 0.873 | 0.573 | True |
| brand2 | 9/16 | 2/33 | 56.25% | 6.06% | 0.775 | 0.669 | False |
| brand3 | 6/9 | 7/91 | 66.67% | 7.69% | 0.943 | 0.473 | False |

## Predeclared representation comparisons

Each representation selects its classifier using inner validation only. These rows cannot be used to choose profile-specific outer-data winners.

| Profile | Representation | Recall | FPR | AUC | AP | Gates |
|---|---|---:|---:|---:|---:|---|
| brand1 | combined | 70.00% | 8.93% | 0.891 | 0.573 | True |
| brand1 | old | 60.00% | 7.74% | 0.837 | 0.645 | False |
| brand1 | response | 66.67% | 7.14% | 0.826 | 0.522 | False |
| brand2 | combined | 50.00% | 3.03% | 0.760 | 0.685 | False |
| brand2 | old | 56.25% | 3.03% | 0.709 | 0.693 | False |
| brand2 | response | 50.00% | 6.06% | 0.759 | 0.634 | False |
| brand3 | combined | 77.78% | 7.69% | 0.949 | 0.513 | True |
| brand3 | old | 55.56% | 7.69% | 0.937 | 0.462 | False |
| brand3 | response | 33.33% | 5.49% | 0.871 | 0.314 | False |

## Interpretation

- The combined representation meets numeric development gates for brand1 and brand3, but fails brand2. It is not an accepted universal model.
- On brand3, combined features detect 7/9 anomalies vs 5/9 for the original-feature comparison, at the same 7/91 false positives. The preregistered all-candidate selection detects 6/9; we do not replace its result after inspecting outer outcomes.
- On brand1, combined features detect 21/30 vs 18/30 for original features, with false positives increasing from 13/168 to 15/168.
- Brand2 remains the clearest sensitivity blocker: primary policy detects 9/16; combined features detect 8/16. At least 12/16 detections are required to reach the 70% gate for this sample.
- This supports further investigation of augmentation, not a claim that residuals universally improve detection. Candidate selection, limited anomaly counts and reuse of disclosed EVs constrain the conclusion. Confidence intervals are retained in summary.json and comparison.csv.
- Compared with historical v9, primary recall changes 56.67→70.00%, 50.00→56.25%, 55.56→66.67% for brand1/2/3. Different candidate sets mean this historical comparison does not isolate the feature change; the within-v11 representation comparisons above do.

## Evidence and checks

All 700,582 raw snippets were ingested through the unchanged v10 extractor; 699,199 remained after predefined QC/deduplication. Raw archives and source-feature cache identities are recorded in summary.json. Every inner response model is refitted on its own normal FIT EVs; no saved outer predictions train the classifier.

The 719 checks cover code/data/protocol identities, split separation, normal-only response fitting roles, coverage, inner candidate selection, correspondence to fixed-candidate predictions, calibration thresholds and tail ranks, metrics and gates, and response-transform isolation under synthetic outer perturbation. Verification does not substitute for an independent EV test.

## Decision and next work

Keep Battery validation ACTIVE and retain all v9/v10 evidence. Analyze persistent brand2 misses and inner/outer selection stability before registering another finite experiment. Do not lower gates, retune on outer outcomes or choose a separate outer-data winner per profile. A compatible new physical-EV cohort and frozen final procedure remain necessary; DTI is unscored pending channel/scaler/identity clarification.

See [protocol and reproduction](../../../docs/FEATURE_AUGMENTATION_V11.md), `inner_predictions.csv`, `outer_all.csv`, `outer_selected.csv`, `selection.csv`, `roles.csv`, `calibration.csv`, `comparison.csv`, `summary.json` and `verification.json`.
