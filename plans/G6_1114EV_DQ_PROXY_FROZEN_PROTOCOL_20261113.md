# HealthCar G6 — 1,114 real-EV public summary: vehicle-held-out dQ proxy benchmark

**Frozen protocol written before training/scoring the original dataset (13 November 2026).**

## Provenance and labels

Primary public source: [SekyungHan/battery-epidemiology](https://github.com/SekyungHan/battery-epidemiology), commit `d35101f7f9f564b343fef2a59e9b7cf85ed91429`, `data/battery_epidemiology_anonymized.csv`, Git blob SHA-1 `cc09b03a6c3c9ee45b0eb97785a39bc2c23c1f79`. Associated [March 2026 arXiv preprint](https://arxiv.org/abs/2603.21592) and [code/data release](https://github.com/SekyungHan/battery-epidemiology/blob/main/README.md), CC BY 4.0 data, MIT code.

This is **1,114 de-identified real EV summaries**, one record per physical vehicle, from a commercial OBD-II fleet. Original time series, event dates, and per-session data are **NOT PUBLIC**. The released `dq_median` is median slow-charge **partial voltage-window dQ in ampere-hours** (physically derived charge metric), **NOT independently measured full-pack reference capacity**, capacity SOH, or service-confirmed fault label. The public `bms_soh` is manufacturer/BMS-reported percent (and absent for 384/1,114 EVs), and is never a model feature or target in this benchmark.

The paper's laboratory validation on matched **cells**, and CC-CV charge correlation, do NOT turn each published vehicle `dq_median` into bench-measured full-pack SOH.

## Fully fixed and limited learning task

**Question:** Can a simple, cross-sectional four-variable model reproduce held-out vehicles' **within-platform, partial-window dQ indicator** better than a constant training mean? Not future prediction.

- Read exact released CSV, reject any bytes differing from the **pinned Git blob SHA-1**; record its SHA-256; never commit raw vehicle records or per-vehicle scores.
- Exactly one de-identified `vehicle_id` per source row; require **1114 total unique**, **54 expected columns**, source audit. Count all sources and missing labels.
- Valid target `dq_median`: positive finite Ah **and** at least one corresponding `n_dq_profiles`. Rows without target are not scored and their counts are retained. Do not replace/correct extreme values.
- Analyze each distinct `analysis_subgroup` **separately**, never pool absolute dQ Ah across different cell-count/voltage architectures. Include every subgroup with **≥20** valid source vehicle summaries. Retain all excluded subgroup names/counts with the reason; don't select by model performance.
- **Features only**: `log1p(max_mileage)` (rounded kilometer odometer), `avg_soc` (%), `avg_temp` (°C), `data_months` (duration of the *same observed source period*). Train-only median imputation on missing features, then train-only mean/std standardization. Never use `dq_cv`, `n_dq_profiles`, `bms_soh`, `kwh_per_soc_median`, `sac_range`, `cell_v_std` or any inferred charge-capacity feature as predictor.
- Five vehicle-held-out folds, **deterministic hashed pseudonym ranking** within each platform using public `vehicle_id` and fixed salt `healthcar-ev-dq-summary-20261113-v1`; fold index = rank mod 5, avoiding random row split or target-based partitioning. Each EV appears in exactly one fold's test set.
- **Baseline A:** training-only arithmetic mean of the source `dq_median` within the same platform.
- **Model B:** ordinary linear ridge regression on the **four standardized features**, unpenalized intercept, **fixed alpha = 10**, trained on each platform's four folds; no cross-validation, hyperparameter sweep, label thresholds or post-hoc model choice.
- Report per-platform total eligible vehicles, 5-fold complete out-of-fold MAE in original **dQ Ah** for both approaches, and number of platforms where each wins. Aggregate across platforms only as **macro mean of per-platform model/baseline MAE ratios**; retain individual MAEs because absolute dQ Ah scale differs by physical pack platform. No misleading overall true SOH accuracy.
- If source/target counts or input schema not supported, **fail closed**, do not relabel a subgroup or interpolate labels. Absolute train-only mean is the only primary baseline.

## Nonclaim policy

No regression result herein is HealthCar's frozen Battery A/B model. No lab reference capacity/SOH, dated failure prognosis, independent development-source holdout, external fault recall/FPR, calibration guarantee, vehicle health probability or G6 milestone achieved. Cross-sectional features are computed from the *same observation window* as the dQ outcome; therefore this is a **same-window held-out vehicle proxy reproduction** benchmark, NOT future-period forecasting.

This may evaluate hundreds of entirely unseen **vehicles within this one author's public dataset**, but is not an independent field validation of the HealthCar production pipeline across distinct primary sources.

**Mandatory report flags:** `target_is_partial_charge_proxy=true`, `reference_capacity_measured_independently=false`, `original_healthcar_model_scored=false`, `future_time_forecast=false`, `battery_g6_accepted=false`.
