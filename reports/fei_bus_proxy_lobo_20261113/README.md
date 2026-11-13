# G6 — real four-commercial-EV proxy-SOH leave-one-vehicle-out experiment

**Executed on 13 November 2026** against original publicly downloadable author CSVs, [Zicheng Fei, *Real EV dataset* v3, DOI 10.17632/j9ky68gnd3.3](https://data.mendeley.com/datasets/j9ky68gnd3/3).

**Primary result: the simple mileage-only ridge regression did NOT outperform an equal-vehicle-weighted training-mean baseline.** These are results on an **undocumented SOH proxy**, NOT actual measured capacity/SOH accuracy, and NOT HealthCar's original Battery model.

## Original source and integrity

Original Mendeley **public API** provided exact byte sizes and SHA-256 for four files; downloaded files were independently hashed in an isolated GitHub Actions runner and all **4/4 hashes matched**:

| Publisher file (public pseudonym) | Bytes | Original SHA-256 |
|---|---:|---|
| `vin1.csv` | 2,366 | `61d33c73e7c78698795f47092d322c6d340ef1888b7a73968052b6088e6a4b56` |
| `vin5.csv` | 3,791 | `a5e4937c2e4f76875373f09c0cfbca8a9e9c8b897ed4d29ac9a19c61446fa777` |
| `vin12.csv` | 7,723 | `7b476bbb994bf081ef7a176e820406afb16c76e543cc4fb68c589930342247f9` |
| `vin19.csv` | 1,667 | `557500445f47b51deff634ca8ed527a7200463140b18b83536ae99170317436e` |

**All 662 original rows were usable** (101 + 161 + 329 + 71). No original CSV or per-row predictions were committed or uploaded: only the API hash manifest and an aggregate JSON were retained. Source has CC BY 4.0 as shown by the publisher's record; relevant dataset attribution is this author's version 3.

## Protocol and model

[Protocol frozen before downloading/inspecting these four original files](../../plans/G6_FEI_BUS_PROXY_LOBO_PROTOCOL_20261113.md).

- Four **leave-one-physical-bus-out** folds (train on all rows of the other three, test on all rows of one bus); no within-vehicle random split, no chronological extrapolation.
- Predictor: original column `mileage` *alone* (published unit not defined; km inferred by secondary curator).
- Label: original `SOH` column *as an unvalidated numerical proxy*; publisher does **not** give ground-truth method.
- Baseline: training-only mean proxy SOH with **equal vehicle weighting** (not mean of all rows dominated by longest bus).
- Comparison: training-only weighted standardized mileage ridge regression, **fixed penalty 1.0**, intercept included. No hyperparameter search or clipping.
- **`SOH(OCV)` is NEVER a feature**, avoiding potential same-source target leakage. The `SOH(OCV)` series reaches implausibly >1 values and is not reference capacity.

## Actually observed held-out bus results

All metrics are **absolute errors in the original undocumented SOH proxy scale**, not percent accuracy or true capacity units:

| Held-out whole bus | Test rows | Equal-bus mean MAE | Fixed mileage ridge MAE | Winner |
|---|---:|---:|---:|---|
| `vin1` | 101 | **0.063177** | 0.063928 | Constant |
| `vin5` | 161 | **0.046580** | 0.046978 | Constant |
| `vin12` | 329 | 0.095771 | **0.095527** | Ridge (slightly) |
| `vin19` | 71 | **0.059017** | 0.060862 | Constant |
| **Unweighted mean across four held-out buses** | — | **0.066136** | 0.066824 | **Constant** |

The fixed ridge was **0.000688 proxy units worse** on average. This is a modest *negative transfer result*, not proof that mileage is generally useless for battery aging or that one model is statistically superior. There are only four physical bus groups.

### Actual source-label and time cautions

| Source bus alias | Observed `SOH` range | Backwards mileage jumps in released row order | `SOH(OCV)` records above 1 |
|---|---|---:|---:|
| `vin1` | 0.4782–0.9703 | 8 | 11 |
| `vin5` | 0.5470–0.9726 | 5 | 8 |
| `vin12` | 0.7896–1.0281 | 20 | 207 |
| `vin19` | 0.5516–0.9796 | 5 | 11 |
| **Total** | — | **38** | **237** |

There are **no calendar timestamps**. Source row order is not chronological (38 backwards-mileage jumps), and neither `SOH` nor `SOH(OCV)` has an author-documented measurement procedure. A proxy above 1 or an OCV index above 1 should not be silently clipped into a physical capacity ratio, and mileage must not be treated as source acquisition time.

## What this DOES and DOES NOT demonstrate

**Executed and reproducible:**
- Four source-author records downloaded with matching published SHA-256.
- Real-field CSVs from four distinct *source-pseudonym* electric buses, group-held-out transfer baseline trained and scored on raw published proxy columns, negative baseline comparison faithfully reported.
- A repeatable, deterministic Python 3.11+ program `scripts/benchmark_fei_bus_proxy.py` and synthetic no-acceptance tests.

**Not established:**
- Not the HealthCar frozen Battery A or Battery B trained system.
- Not ground-truth independently measured capacity or true vehicle SOH, model generalization to passenger EV, or event-dated faults.
- No verified units or scale for `mileage`; no source clock, no causal degradation rate, no RUL.
- No source-proven physical overlap/adjudicated labels, no independent passenger EV health prediction metrics.

**G6 decision:** `REAL_BUS_PROXY_ONLY_LEAVE_ONE_VEHICLE_OUT` with `target_is_independently_measured_reference_soh=false`, `battery_g6_accepted=false`.

The stronger [RWTH nine-EV chassis-dynamometer source](https://publications.rwth-aachen.de/record/979878) remains an external capacity-reference candidate but the public download endpoint presented a browser challenge in GitHub Actions. It was **not acquired**; no bypass, capacity verification or model score was made.
