# Conditional response v10 — development experiment

Registered on 4 November 2026 in `protocols/conditional_response_v10_freeze.json`, with code, source-metadata and split hashes fixed before scoring. All 347 NC2023 vehicles were exposed in previous development. This is not an independent external test.

The response model uses mean current/SOC, current variation, SOC change and initial voltage/temperature to estimate snippet voltage/temperature changes and mean cell voltage/temperature spreads. It predicts retrospective snippet responses, not a future failure event. A weighted constant normal-response baseline is compared with a fixed quadratic Ridge model. Every normal FIT vehicle has equal total training weight; response scaling and model fitting exclude calibration and outer vehicles. No anomalous FIT data is used.

Eight fixed comparisons cross constant/Ridge, full/256-sample histories and q90/top-10%-mean pooling. All are reported; no winner is selected from outer outcomes. Thresholds use the same normal-only finite-sample calibration rule and whole-vehicle outer roles as v7. Gates remain AUC >=0.75, recall >=0.70, FPR <=0.10, AP above profile prevalence, with full vehicle coverage.

QC rejects malformed/nonfinite/non-increasing-time snippets and inverted extrema; it does not repair temperatures. Cross-vehicle duplicate signals are excluded. Exclusion counts are reported. Outer vehicles with no clean snippets remain in the denominator as unsupported non-detections and cannot receive a PASS. Calibration without clean data stops the run. The 256 sample is selected after this QC, so old v9 comparisons are descriptive; controlled sampling comparisons are within v10.

## Reproduce

From `components/battery/ev_validation`, using the pinned Python 3.12 environment:

```bash
python scripts/fetch_nc_error_analysis_sources.py /path/to/nc2023_raw
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/conditional_response_v10.py \
  --raw /path/to/nc2023_raw --cache /path/to/v10_cache --out /path/to/new_v10_results
python scripts/verify_conditional_v10.py /path/to/new_v10_results
```

On Windows, set the two thread environment variables separately before invoking Python. Source archives total approximately 1.48 GB. The intermediate cache is regenerable and is not committed. Completed results cannot be overwritten by the entry point. The retained results folder is `reports/experiments/20261104_conditional_v10/`.

A successful development variant would still require a fixed selection procedure and a compatible new physical-EV cohort before external acceptance. No DTI scoring, capacity-model changes, live SOH or final integration is part of this experiment.
