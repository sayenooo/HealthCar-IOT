# Full original Thermal frozen-model numerical replay — ALL 169,208 eligible predictions PASS (13 November 2026)

## Observed original-source execution

A second independent private local Python 3.13.5 calculation completed the **entire historical Thermal research task** from the genuine 10-second completed CUPRA grid, loading the original source's **16 frozen research models** and comparing each regression output to the original ZIP's `results/healthcar_thermal_events.jsonl`. The procedure is deliberately **not** the current Draft PR #14 stateful new-input adapter; it evaluates historical original source-label-eligible model predictions and verifies numerical reproducibility only.

- Original full research ZIP SHA-256 `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`.
- Original completed 10-second source grid SHA-256 `a32702992e8bdb967323e3a2dc97dc1e5aef52d6950921bc09162c0483961bbe`.
- The original Parquet was read using **strict SHA-bound Snappy + Thrift dictionary/RLE decoding** (normal PyArrow/fastparquet is absent in the local runner). Decoding reconstituted **90,579 source snapshots**, 18 exact source columns, **1,683 session IDs**, and all four vehicle-specific counts.
- The original immutable archived `HealthCar_Thermal/scripts/run_thermal.py` implementation (SHA-256 `3057cdbd27c5d60611d0ec2a4e7b45def5194d50dd31af0a45e64dc503c9900b`) was loaded from the original verified ZIP and used for its original source-derived `base_features` and `predict` methods, not an independently invented feature set.
- Eligibility was reconstructed using original protocol's temporal rule: eight causal input features available at issue time, no missing temperature anywhere between issue and target, **future target source measurement timestamp strictly after issue**, and exact source session separation. The **future target** was used for *evaluation eligibility only*, never passed to the frozen predictor.
- The local execution independently found exactly the original published eligible row totals, then ran the **16 original frozen joblib models**, grouped by their correct held-out vehicle and horizon. No training, calibration, threshold editing or model selection was performed.
- Every original model output was matched by `(asset_id, issued_at, horizon_s)` to the original pinned archived `healthcar_thermal_events.jsonl`; both streams have **169,208 unique keys**, with **zero missing keys, zero extra keys, zero mismatched values** at absolute tolerance 1e-9 °C. Observed maximum absolute difference was **exactly 0.0 °C**.

| Original nominal horizon | Eligible reconstructed predictions | Full archived reference matched | Largest absolute difference |
|---|---:|---:|---:|
| h10, monitoring expectation at +10 seconds | 51,709 | 51,709 | 0.0 °C |
| h30, prospective indicator +30 seconds | 46,704 | 46,704 | 0.0 °C |
| h60, prospective indicator +60 seconds | 40,227 | 40,227 | 0.0 °C |
| h120, prospective indicator +120 seconds | 30,568 | 30,568 | 0.0 °C |
| **TOTAL** | **169,208** | **169,208** | **0.0 °C** |

**Measured local numeric replay wall time** approximately **5.20 seconds** from in-memory decoded grid through original vectorized source features, original frozen model predictions, streamed archived reference decoding, and strict key/value comparison (excluding preliminary original ZIP hashing, compressed source decoding, model package setup and any new normalized runtime event generation). **Do not compare this 5.2 s number as if it were the older timed-out 362,316-stateful-output full G5 run.** The algorithms and workloads are materially different; no speedup or end-to-end latency factor for the full runtime is established.

### Example original source segment

The same source SHA-verified data gave `CUP2_00305`: **406 snapshots, 366 valid sequential original features, 30 warmup and 10 insufficient-data records**. Original sequential `StreamFeatures` and original vectorized `base_features` were exactly equal on all 366 valid causal feature rows (absolute <=1e-12), and all **1,267 / 1,267** selected original reference predictions from that segment matched to **0.0 °C**, split 356/337/311/263 by the same four horizons.

The earlier example `CUP2_00343` had 807 archived snapshots but **zero complete five-signal rows**; it was removed from the new-input guide in favor of the genuine valid `CUP2_00305`.

## New code / remaining acceptance

- `scripts/read_pinned_thermal_grid.py` is an optional narrowly supported original SHA-pinned grid decoder with tested local full-source execution; it does not read arbitrary Parquet files.
- `scripts/run_thermal_new_input.py` now falls back to this decoder **only when the regular Parquet engine raises ImportError**. The full original-package SHA and source-member hashes are checked before attempting the fallback.
- GitHub Actions remains **blocked before runner allocation**. The new strict decoder's repository implementation and synthetic unit tests have **not** completed CI green in Python 3.11/3.12. Do not claim GitHub CI PASS.
- The actual latest source-aware `prepare_thermal_verified_input.py` plus `run_thermal_new_input.py` was **not** independently executed from its exact current branch code on the original ZIP. This new-input integration and the newer full **90,579 source snapshots × four normalized branches = 362,316 stateful results** remain separately OPEN.
- The earlier real five-original-package G5 run **FAILED** when its Thermal stage hit an old 900-second timeout at 355,779/362,316 partial results. The 1800-second change still requires a new complete original-run proof. This historical vectorized result does **not** make G5 12/12 or G6 independent full-run acceptance true.
- No physical EV cooling-system fault labels, fault/control cohort, true fault probability, product reliability, full unified EV identity, or clinical/consumer safety claims are established by this numerical replay.

Original assets, model bytes, raw signals and individual predictions remain private. Aggregate JSON report was generated locally; publish only these aggregate statistics and the exact original source identity/hash contracts. PR #14 remains Draft; `main` unchanged.
