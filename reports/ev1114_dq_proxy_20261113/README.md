# G6 — first vehicle-held-out benchmark on 846 public real-EV summaries

**Executed 13 November 2026**; **source QC and code CI PASS**, but **Battery G6 scientific acceptance remains FALSE**.

## Original source and reproducibility

The source is the authors' openly released [Battery Epidemiology](https://github.com/SekyungHan/battery-epidemiology) data supporting *Battery health reporting fails independent validation across manufacturers* ([March 2026 arXiv preprint](https://arxiv.org/abs/2603.21592)). Public author-data license **CC BY 4.0**; acknowledge original six paper authors and the published GitHub data package.

- Original published revision: `d35101f7f9f564b343fef2a59e9b7cf85ed91429`.
- Pinned original CSV Git blob: `cc09b03a6c3c9ee45b0eb97785a39bc2c23c1f79`.
- Actual downloaded byte SHA-256: `a1a6618e7f61ff884eaa51d11036b12eed5357456b90a33f2d7333e38307e5a9`.
- **1,114** unique published anonymized vehicle IDs; **54** columns; **906** have usable positive slow-charge `dq_median` with `n_dq_profiles ≥1`; **208** do not.
- **384/1114** cars lack BMS-reported `bms_soh`, including 382 source MEB EVs. This availability issue is recorded but the BMS SOH field is neither a training feature nor a target in this experiment.
- These are real cars **as reported by the source authors**. The public file is a **one-record-per-car cross-sectional summary**. HealthCar did not inspect raw telematics, individual full vehicle identities, dated fault outcomes, reference-capacity bench measurements or independently verified source-to-development overlap.

**Model target is `dq_median` in Ah**: the author's derived median charge increment over a partial voltage window. It is *not* a full pack capacity (Ah), an independently adjudicated true SOH (%) or a label for an event-dated failure. Results below cannot be converted to true reference-SOH MAE without separately validated original measurement protocols and time windows.

## Exact precommitted experiment

See [frozen protocol](../../plans/G6_1114EV_DQ_PROXY_FROZEN_PROTOCOL_20261113.md), authored before running original-source outcome scoring, and executable `scripts/benchmark_1114ev_dq_proxy.py`.

- Include all publicly described `analysis_subgroup` platforms with at least **20** valid source vehicle dQ records. Eight platforms qualify, together **846 cars**. Eleven smaller groups (60 target-observed cars) are excluded for minimum-support reasons; *not* selected by estimated model performance.
- Keep **absolute dQ prediction and evaluation within each platform**, to avoid mixing different physical cell counts, battery voltage windows and pack capacities.
- Five held-out vehicle folds per platform, deterministic salted SHA-256 of the anonymized source vehicle ID. Each physical source record occurs once in a test fold and is excluded from that fold's training; all **846** eligible cars get one out-of-fold prediction internally.
- **Baseline:** training-only mean `dq_median` for the same platform.
- **Fixed model:** a new ordinary ridge linear regression with alpha **10**, four source summary predictors `log1p(max_mileage)`, `avg_soc`, `avg_temp`, `data_months`; training-only median imputation and feature scaling. No hyperparameter tuning against held-out results.
- **Explicit exclusions:** `bms_soh`, `dq_cv`, `dq_median` itself, `n_dq_profiles`, `kwh_per_soc_median`, `sac_range` and voltage features that might encode target signal. No holdout target labels or features enter training preprocessing.
- MAE is in **partial-dQ Ah**, within subgroup. Relative model/baseline MAE ratios are averaged equally over the eight physical platform groups (not over all raw time-series samples). No row-wise dataset split or false independent source claim.

## Actually measured held-out EV results

**The ridge model has a lower dQ proxy MAE on 7/8 platforms.** Each metric is a true out-of-fold error against **the author's derived partial-dQ target**, never true battery capacity.

| Original source subgroup | Physical source EVs scored | Train-mean baseline MAE, Ah | Fixed ridge MAE, Ah | Ridge / baseline |
|---|---:|---:|---:|---:|
| Casper_84S | 20 | 0.209110 | **0.204961** | 0.980158 |
| Commercial_90S | 81 | 0.467822 | **0.338158** | 0.722834 |
| EV3_93S | 35 | 0.723520 | **0.704587** | 0.973832 |
| EV6_platform | 180 | 0.323934 | **0.281424** | 0.868772 |
| HK_96S | 49 | 1.830992 | **1.728230** | 0.943876 |
| IONIQ5 | 63 | 0.213785 | **0.213694** | 0.999575 |
| MEB_96S | 357 | 2.072431 | **1.344417** | 0.648715 |
| Niro_Kona_98S | 61 | **0.436179** | 0.454356 | 1.041674 |
| **Total** | **846** | *Different platform scales: no pooled absolute MAE* | *Same* | **Macro mean ratio 0.897430** |

- A macro per-platform **ridge/baseline MAE ratio of 0.89743** corresponds to ~**10.3% mean reduction in within-platform baseline-normalized partial-dQ error**, not a universal EV SOH prediction accuracy.
- One platform, **Niro_Kona_98S**, was worse; **IONIQ5** was effectively tied, although the ridge MAE was numerically smaller by ~0.000091 Ah. These outcomes are retained, not suppressed.
- The improvement within MEB is a cross-sectional dQ proxy association in an author dataset where **BMS SOH is unavailable for every MEB vehicle**, not proof that our model recovered hidden manufacturer SOH.
- Do not attach p-values or 95% confidence intervals to platform counts (only eight platforms). The observation window is retrospective and usage summaries can co-vary with current health.

## Limits preventing G6 acceptance

1. **Different task**: we trained a *new simple proxy regressor*, not the HealthCar production/frozen Battery A or Battery B model.
2. **Not true SOH**: public `dq_median` is author-derived charge over a **partial voltage window**; no independent full-pack reference capacity is supplied per EV.
3. **Not a future forecast**: `avg_soc`, `avg_temp`, `data_months` and target are summaries over the **same observation period**. The model did not predict any later physical condition or fault time.
4. **Source sample and privacy**: author cohort consists of commercial OBD monitoring subscribers and may not represent all EVs. Raw telematics and detailed calibration/dated fault labels are unavailable publicly. We do not publish source per-vehicle rows or predictions.
5. **Not external G6**: even when held-out IDs never enter training, this is within **one already-public source family**, not frozen HealthCar external model evaluation on a novel source with lab-confirmed labels.
6. **Independence of original cars:** unique de-identified IDs were checked, but actual VIN/pack physical non-overlap with other HealthCar training sources was not independently checked.

**Scientific status:** `REAL_EV_SUMMARY_HELDOUT_PARTIAL_DQ_PROXY_ONLY`. Flags: `target_is_partial_charge_proxy=true`; `reference_capacity_measured_independently=false`; `original_healthcar_model_scored=false`; `future_time_forecast=false`; `battery_g6_accepted=false`.

This source is promising for training-stage research and benchmarking robustness. The independent-capacity/dated-fault requirement in [G6 issue #6](https://github.com/sayenooo/ev-health-monitoring-and-predictive-maintenance-system/issues/6) remains unresolved.
