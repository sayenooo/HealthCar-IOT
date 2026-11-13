# G6 source-to-frozen-Battery-runtime admission (post-benchmark protocol)

**13 November 2026.** The 846-EV partial-dQ study is already complete and is
**not** a frozen HealthCar Battery A/B transfer score. This new gate tests
whether the *author's untouched, pinned 1,114-EV summary dataset* supplies the
actual signals and physical identity/clock contracts needed by HealthCar's
existing frozen runtimes. It **does not** reinterpret the original source.

## Grounded existing interfaces

**Battery A: actual BMW voltage monitor**
- `components/battery/scripts/battery_runtime.py`, `docs/BATTERY_RUNTIME.md`.
- The runtime is **source-bound**: BMW original known trip IDs,
  `BMW_I3_SOURCE_VEHICLE_UNVERIFIED_ID`, one frozen model per trip.
- One row must be a completed **10-second window of 100 original 0.1-second
  samples**, at `window_end_s` increasing in steps of ten. It must supply
  `asset_id`, `trip_id`, `window_end_s`, and measured numerical:
  `current_a`, `soc_pct`, `battery_temp_c`, `ambient_temp_c`,
  `speed_kmh`, `accel_mps2`, `voltage_v`. A voltage predicted for the
  concurrent window is a *current expected-voltage residual*, not a future
  failure probability.

**Battery B: frozen NASA laboratory-cell SOH**
- `src/healthcar/inference.py` and `src/healthcar/forecasting.py`.
- `load_cells` requires `battery_id`, `discharge_index`, `capacity_ah`
  on multiple actual measured discharge cycles for each **lab cell**.
  `newest_feature_row` needs at least six cycles, normalizes by the first
  measured discharge capacity, and constructs `soh_now`, lags and trailing
  slopes for horizon 1/5/10 **recorded cycles**. An observed road EV charging
  `dq_median` is not any of those discharge reference measurements.

**Battery G6 fault evaluation**
- The current NC2023/DTI field anomaly work requires *compatible* vehicle
  time-series inputs and real confirmed normal/fault evidence. Source
  summaries have **no dated faults, no original fragment-level telemetry** and
  no verified physically independent fault cohort.

## New actual public candidate

Pinned [SekyungHan/battery-epidemiology](https://github.com/SekyungHan/battery-epidemiology)
original revision `d35101f7f9f564b343fef2a59e9b7cf85ed91429` (public
[columns](https://github.com/SekyungHan/battery-epidemiology/blob/main/data/COLUMNS.md)).
This file is **one aggregate per anonymized road EV**, not a measured 10-second
BMW source window or a sequence of discharge cycles. `avg_pack_v`,
`avg_soc`, `avg_temp`, and `avg_speed` describe *whole-period averages*,
not corresponding instant BMW runtime values. Its `avg_temp` is **ambient**
temperature, not demonstrated battery cell/pack temperature; `dq_median` is a
**partial charging-window Ah proxy**, not independent `capacity_ah` or SOH.

## Fail-closed outcome protocol

1. Verify the exact author CSV **Git blob SHA-1**, 1,114 unique IDs and
   54-column schema using the existing `read_original_csv` source verifier.
2. Inspect only **schema and aggregate counts**. Do **not** create one model
   input per published EV or reinterpret averaged source columns as 10-second
   windows. Do not use BMS SOH or dQ as reference SOH labels.
3. For the source as released, Battery A BMW runtime must be **BLOCKED** for
   missing window clock/paired signals and for its **hard-bound BMW trip**.
   Battery B frozen lab forecast must be **BLOCKED** for absent real
   chronological discharge capacity records, lab-cell identity and first
   discharge reference.
4. Include a **valid task-aware unavailable result** for the *source as a
   whole* (not a fabricated per-vehicle model score) using the shared
   `healthcar.component_result.v1` adapter for Battery A.
5. Report zero scored EVs, zero physical-fault predictions, zero independently
   measured reference capacities. Even if a future CSV adds similarly named
   averages, those are not validated runtime inputs.
6. The only allowed next step for real transfer is to obtain *raw source*
   windows/cycles and explicit source-specific unit/time mapping, a compatible
   frozen model with transfer approval, reference outcomes and vehicle overlap
   checks. Any recalibration or fitting requires a separately predeclared
   **new study** and cannot score the same held-out cohort as untouched.

**No new external model score is expected**. This is a *safety and science
integration gate*, designed to make the unsupported state executable and
visible rather than silently call a source-incompatible model.

Always: `current_bmw_runtime_admitted=false`,
`frozen_lab_soh_runtime_admitted=false`,
`external_healthcar_ev_model_scored=false`,
`battery_g6_accepted=false`.
