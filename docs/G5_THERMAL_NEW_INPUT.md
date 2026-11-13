# HealthCar G5 — Thermal CUPRA new-input, source-bound completed 10s snapshots

**Scope:** This is a strict historical source-input adapter for the **four TUM CUPRA Born** recordings. It is not new live vehicle telemetry, a cooling-fault diagnosis or a physical failure probability. It uses only the exact SHA-256-approved original Thermal ZIP; the caller cannot supply a different model.

## Run one safe source segment

```bash
python scripts/prepare_thermal_verified_input.py \
  --original-thermal-zip "/private/HealthCar_Thermal_Research_Package(2).zip" \
  --asset CUP2 --session CUP2_00305 --limit 20 \
  --output-dir /private/thermal_cup2_source

python scripts/run_thermal_new_input.py \
  --manifest /private/thermal_cup2_source/manifest.json \
  --input /private/thermal_cup2_source/completed_snapshots.csv \
  --original-thermal-zip "/private/HealthCar_Thermal_Research_Package(2).zip" \
  --output-dir /private/thermal_cup2_scored
```

Python 3.11/3.12 and `requirements-integration.txt` (including PyArrow) are recommended. If PyArrow is unavailable, the adapter additionally supports a **strict original-grid-only fallback** (`scripts/read_pinned_thermal_grid.py`) using Python `thrift` and the system `libsnappy.so.1`; this decoder refuses any file whose content SHA differs from the single immutable original 10-second grid. It is not a general Parquet reader.

The original ZIP must match `6da89f202900fcab9d2d624ae4fcb34155a7d3c1ea70ad189a22c1a0d254e8b4`. Both commands independently validate the original `data/processed/thermal_grid_10s.parquet` member against the pinned `runtime_sources.json`. The producer exports a **chronological prefix** of exactly one original vehicle segment; original grid: **90,579 completed snapshots total**, across four CUPRA vehicles. No arbitrary cherry-picked ranges, vehicle/session mixing or future evaluation target columns are accepted.

The CSV fields are `asset_id,session_id,time` and, for **each of five signals** `temp,stator,speed,ambient,aux`, exactly `signal,signal_age_s,signal_source_time`. Original source signal timestamps are included to preserve observation freshness; there are no future temperatures, labels, cross-sensor target values, caller-supplied lag/slope/forecast values, or diagnostic risk numbers. Missing original sensor values are retained as blanks and are converted to missing numerical observations for original runtime abstentions.

The parser rejects any changed source clock, source identity, missing/original value mismatch, value tampering **even if the input SHA is rewritten**, out-of-order/repeated source rows, extra columns, altered task/model/horizon/clock manifest, or an unpinned original ZIP. Every scalar input is compared to its original archived 10-second grid source; the four frozen `{asset}_h{10,30,60,120}.joblib` model members are verified by original SHA-256 **before deserialization**.

The output is a new `thermal_new_input_results.jsonl` with **four normalized events for each snapshot**: delayed 10-second assessment and separately issued **+30/+60/+120 second** predictions. Each task inherits the existing `ThermalSessionRuntime` state rules: temperature warmup, stale sensors, strictly increasing original 10s clocks, one pending forecast assessed only at its target time, 3-excursion notice/2-normal close, forecast abstentions and empirical, unverified-coverage residual bands. Unavailable predictions are **not** a healthy outcome. A single source segment is one asset/state; no cross-car synthetic vehicle identity exists.

Each new run's summary rehashes input CSV, model blobs and output JSONL. Any failure before model inference refuses a completed output. These scripts run published completed snapshots only; **no source raw parquet-to-grid ETL is rerun**, so physical signal timestamp provenance still depends on the pinned research package.

## Performance and acceptance caveat

The historical full five-component G5 rerun with the original Thermal replay verifier reached **355,779 / 362,316** emitted results before the old **900-second timeout**, making the full original run **FAILED**. Stage timeout was raised to **1800 seconds**, but **this increase is not itself a new successful original 12/12 result**. This new-input per-segment path supports small bounded runs and source-specific input/output verification. Its success **does not fix the full replay's 90k-row duration automatically**, nor establish five-component G5/G6 acceptance, independent EV fault labels or live latency.

CI tests use synthetic source grids and frozen stand-in models, not the original 183 MB ZIP. A real original ZIP run must be independently recorded, with exact commit, run count, source SHA and environment. `g5_full_acceptance=false` and `g6_independent_ev_acceptance=false` remain.


## Original source numerical checkpoint — CUP2_00305

An independent offline experiment in Python 3.13.5 read the **actual pinned** Thermal grid without PyArrow, reconstructed all 90,579 rows × 18 columns with exact source identities/timestamps, and compared chronological `CUP2_00305` features against the original immutable research implementation. That segment contains **406 snapshots**, **366 valid sequential feature rows**, and **1,267 / 1,267 original reference model predictions exactly matched** (`h10=356`, `h30=337`, `h60=311`, `h120=263`; maximum absolute difference **0.0 °C**). The new source-only reader decodes dictionary/RLE/Snappy pages and checks fixed source SHA/row/schema/vehicle counts. Original source calculations were compared to immutable ZIP reference objects; the current **new producer+adapter CLI has not yet been independently executed from its exact GitHub commit** because hosted GitHub Actions jobs have no runner allocation. This original numerical result is not independent EV fault validation and not a complete five-ZIP G5 run.
