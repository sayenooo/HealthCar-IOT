# Feature augmentation v11 — registered 5 November 2026

This is a finite disclosed-development experiment on the same 347 NC2023 EVs. Code and protocol were committed before evaluation at `1b5964b55a37cf5cbc2f387bd31227b4b708d597`. No independent final test or full Battery PASS is claimed.

## Controlled comparison

Three representations: original vehicle features; 12 conditional response features; concatenation. Each uses the same two fixed classifier families: standardized balanced Logistic (C=0.1) and balanced ExtraTrees (300 trees, leaf size 2, max_features=0.5). Seed: 20261105.

Conditional features summarize absolute standardized Ridge residuals for voltage change, temperature change, mean voltage spread and mean temperature spread. For each response, compute median, q90 and the top-10% mean over the full clean history. The response model, input scaler and response scales are refitted exclusively on normal FIT vehicles inside each inner/final split. Each such vehicle has equal total response-training weight. No outer-trained residual features or saved outer scores are reused inside inner validation.

The five outer and three inner vehicle splits, normal calibration rule and thresholds are inherited from v7. Six-candidate selection uses v9's inner operating-point-first rule. Four predeclared policies are evaluated: choose a classifier within each representation, and choose among all six. **Primary policy: all six.** Fixed-representation results are comparisons, not permission to choose an outer-data winner for each profile.

All original gates remain: AUC ≥0.75, recall ≥0.70, FPR ≤0.10, AP above prevalence for every claimed profile. Unsupported source vehicles stop the run rather than shrinking the denominator. Source QC and duplicate exclusions are unchanged from v10. Classifier training uses both labels within FIT; healthy response references use normal FIT only.

## Reproduce

Use the existing pinned Python 3.12 environment in `components/battery/ev_validation`:

```bash
python scripts/fetch_nc_error_analysis_sources.py /path/to/nc2023_raw
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/reproduce_feature_augmentation_v11.py \
  --raw /path/to/nc2023_raw --cache /path/to/response_cache --out /path/to/new_v11_results
python scripts/verify_feature_augmentation_v11.py /path/to/new_v11_results
```

On Windows, set thread environment variables separately. Archives are approximately 1.48 GB. The source feature cache can be regenerated using the unchanged v10 extractor. It is not a learned cross-fold representation: all fitted response transformations occur inside v11 folds. Hash mismatches stop execution. Completed summaries are not overwritten.

Stored evidence includes all inner and outer predictions, per-policy selections, calibration scores, role records and source audits. Verification recomputes metrics, candidate selection, thresholds and calibration ranks and checks transform isolation under perturbation of outer inputs/targets. Round-trip float parsing preserves exact score ties.

The procedure uses completed-snippet information and source-level anomaly labels. It is not a live failure forecast, failure-date model, pack SOH model or DTI evaluation. Prior v9/v10 findings remain separate evidence.

## As-run dependency preservation

The restored v10 dependency used during v11 contained exactly one additional trailing LF compared with its published version. CI identified this byte-level mismatch after publication. `reference/v11/conditional_response_v10.as_run.py` preserves the exact frozen bytes; its parsed Python code is identical to the published v10 source. The wrapper above creates a temporary checkout with that exact dependency before invoking the unchanged frozen v11 entry point. Verification requires both the original frozen hash and the exact one-LF relationship. Neither the frozen protocol, experiment code, metrics nor original v10 source is rewritten.
