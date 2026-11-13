# Executed G6 — 1,114 EV source-to-frozen-Battery input gate

**Executed 13 November 2026** against the **actual original publisher bytes**, not a synthetic source or estimated schema.

## Source verification

- Original source: [Battery Epidemiology](https://github.com/SekyungHan/battery-epidemiology) public 1,114-car aggregate dataset, original author commit `d35101f7f9f564b343fef2a59e9b7cf85ed91429`.
- Verified exact original Git blob SHA-1: `cc09b03a6c3c9ee45b0eb97785a39bc2c23c1f79`.
- Recomputed exact downloaded CSV SHA-256: `a1a6618e7f61ff884eaa51d11036b12eed5357456b90a33f2d7333e38307e5a9`.
- **1,114 rows, 54 columns, 1,114 distinct publicly anonymized EV IDs in 19 publisher subgroups.** This verifies unique published pseudonyms; real-world source VIN/pack identities have **not** been independently audited by HealthCar.
- **906** have the publisher's partial slow-charge `dq_median` measurement/profiles; **730** have BMS-reported `bms_soh` and **384** do not. The two figures refer to distinct source signals, not supervised full-pack measured capacity labels.
- One row describes a **vehicle-level observation-period summary**, not sequential sensor samples, dated repair events, measured discharge cycles or a future label.

[Source-admission protocol](../../plans/G6_1114EV_FROZEN_BATTERY_ADMISSION_20261113.md), executable `scripts/audit_1114ev_frozen_battery_admission.py`, and synthetic regressions `tests/test_1114ev_frozen_battery_admission.py`.

## Actually executed frozen runtime compatibility

| Existing HealthCar task | Required physical input contract | Public source availability | Real source model scores |
|---|---|---|---|
| Frozen **Battery voltage monitoring**, BMW i3 | One **specific original BMW trip** model/ID; exactly 100 underlying 0.1 s readings per completed 10 s window; **7 concurrent measured signals** current, SOC, battery temperature, ambient temperature, speed, acceleration, voltage, plus original increasing trip clock | **BLOCKED**: source is 1 aggregate/vehicle, not the BMW trip; all ten exact runtime input column names absent; no corresponding frozen model artifact or clock | **0 EVs** |
| Frozen **NASA laboratory-cell SOH** | Distinct laboratory **cell**, original `discharge_index`, separately measured `capacity_ah` for at least six ordered cycles to build lag/slope features, first measured cycle reference, horizons 1/5/10 actual discharge cycles | **BLOCKED**: public EV source `dq_median` is partial charging-window Ah, not measured discharge capacity; one row/car, no lab cycles, no first-capacity reference | **0 EVs** |
| NC2023/DTI **independent anomaly/fault** validation | A verified independent physical EV and normal/fault adjudication, aligned field pack/cell voltage, current, SOC, temperature and dated fault/service outcome, frozen model protocol | **BLOCKED**: no individual session telemetry or source-verified dated physical fault outcome in released public CSV | **0 EVs** |

The **seven misleading but superficially similar** public columns are explicitly declared non-equivalent:
`avg_pack_v` ≠ completed-10-second measured `voltage_v`; `avg_soc` ≠ 10-second SoC;
`avg_speed` ≠ 10-second speed; **`avg_temp` is ambient temperature, not pack `battery_temp_c`**;
`data_months` ≠ actual trip source clock or discharge cycle;
`dq_median` ≠ independently discharged `capacity_ah`;
`bms_soh` ≠ independently verified measured SOH.

No model scores, pseudo labels, risk probabilities, or false "healthy" statuses were created. An example generated with the project's actual `healthcar.component_result.v1` API was **unavailable** (reason `missing_input`), **prediction null**, **physical failure probability null**, **no review**, **no notification**, **no fabricated as-of clock**. Its illustrative vehicle ID was not included in exported metadata.

## Why this matters for integrating the research prototype

The previous [846-EV partial-dQ benchmark](../ev1114_dq_proxy_20261113/README.md) remains a legitimate **new, within-platform, source-cross-sectional proxy regression** (ridge improved relative MAE on 7/8 groups). This gate proves that **it is a different input/label/model task** from the frozen existing HealthCar Battery voltage and NASA lab SOH components.

To make a defensible future transfer study, first obtain original **session-level time-series measurement and physical-source identity** (publisher describes de-identified session-level data as available on reasonable request). Then verify time units, sensor calibration, charge window, provenance and target method. Only an *explicit new input adapter* and **frozen evaluation plan with truly heldout EVs** can authorize evaluation. Source averages must not be duplicated into fake 10-second sequences.

For Battery B, independently measured true discharge/reference-capacity labels would be required; for Battery A, adjudicated dated fault and comparable normal controls are mandatory. Neither is available in this public summary.

**Result status:** `SOURCE_TO_FROZEN_BATTERY_INPUTS_NOT_ADMISSIBLE`; `external_healthcar_frozen_model_scored=false`, `physical_failure_probabilities_produced=0`, `reference_capacity_measured_independently=false`, `battery_g6_accepted=false`.

**No changes** to HealthCar frozen models, labels, research acceptance gates, or `main`. Original 417KB CSV and vehicle-level predictions were **not committed**, and only aggregate result metadata are retained.
